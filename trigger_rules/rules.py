"""SNAP v2: bounded, data-only trigger rules. No ROS or network dependencies."""
from dataclasses import dataclass
import json
import math
import operator
from pathlib import Path
import re
import yaml

DIAG = "diagnostic_msgs/msg/DiagnosticArray"
MISSING = object()
OPS = {"==": operator.eq, "!=": operator.ne, ">": operator.gt,
       "<": operator.lt, ">=": operator.ge, "<=": operator.le}
PATH = re.compile(r"[a-zA-Z][a-zA-Z0-9_]*(?:\[[0-9]{1,5}\])?(?:\.[a-zA-Z][a-zA-Z0-9_]*(?:\[[0-9]{1,5}\])?)*")
TOKEN = re.compile(r"\{([^{}]+)\}")


class RuleError(ValueError):
    pass


class StrictLoader(yaml.SafeLoader):
    depth = 0

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent) or self.depth >= 24:
            raise RuleError("YAML aliases or excessive nesting")
        self.depth += 1
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1

    def construct_mapping(self, node, deep=False):
        row = super().construct_mapping(node, deep)
        if len(row) != len(node.value) or any(type(k) is not str for k in row):
            raise RuleError(f"Duplicate or invalid key at line {node.start_mark.line + 1}")
        return row


def require(ok, msg):
    if not ok:
        raise RuleError(msg)


def keys(row, required, optional=()):
    require(type(row) is dict and set(required) <= row.keys() <= set(required).union(optional),
            f"Expected {', '.join(required)}. Optional keys {', '.join(optional)}")


def scalar(x):
    return type(x) in (str, bool, int) or type(x) is float and math.isfinite(x)


def field_path(text):
    require(isinstance(text, str) and len(text) <= 192 and PATH.fullmatch(text),
            f"Invalid field path {text!r}")
    steps = tuple(int(x) if x.isdecimal() else x for x in re.findall(r"\w+", text))
    require(len(steps) <= 16, "Field path is too deep")
    return steps


def read(row, path):
    # Follow only ROS message members, mappings and non-negative array indices.
    for step in path:
        if isinstance(step, int):
            if isinstance(row, (bytes, str, dict)) or not hasattr(row, '__len__') or step >= len(row):
                return MISSING
            row = row[step]
        elif isinstance(row, dict):
            row = row.get(step, MISSING)
        else:
            fields = getattr(type(row), "get_fields_and_field_types", None)
            if not fields or step not in fields():
                return MISSING
            row = getattr(row, step)
        if row is MISSING:
            return row
    if type(row).__module__.startswith("numpy") and getattr(row, "ndim", -1) == 0:
        row = row.item()
    return row if scalar(row) else MISSING


def compare(actual, op, target):
    # DiagnosticArray carries numbers as text. Never compare them lexically.
    if actual is MISSING:
        return None
    if type(target) in (int, float):
        if type(actual) is str:
            try:
                actual = int(actual) if re.fullmatch(r"[+-]?\d+", actual) else float(actual)
            except (ValueError, OverflowError):
                return None
        if type(actual) not in (int, float) or not scalar(actual):
            return None
    elif type(target) is bool and actual in ("true", "false"):
        actual = actual == "true"
    elif type(target) is not type(actual):
        return None
    return OPS[op](actual, target)


def predicate(spec, paths, level=0):
    require(level < 8 and isinstance(spec, dict), "Invalid condition or excessive nesting")
    if 'any' in spec or 'all' in spec:
        mode = 'any' if 'any' in spec else 'all'
        keys(spec, [mode])
        items = spec[mode]
        require(isinstance(items, list) and 1 <= len(items) <= 32, "Expected 1–32 conditions")
        checks = [predicate(x, paths, level+1) for x in items]
        stop = mode == "any"

        def group(row):
            unknown = False
            for check in checks:
                result = check(row)
                if result is stop:
                    return stop
                unknown |= result is None
            return None if unknown else not stop
        return group
    keys(spec, ['field', 'operator', 'value'], ['default'])
    path = field_path(spec['field'])
    paths.add(path)
    op, target = spec['operator'], spec['value']
    require(isinstance(op, str) and op in OPS and scalar(target), "Unsupported operator or operand")
    require(op in ('==','!=') or type(target) in (int,float), "Ordering requires a number")
    default = spec.get('default', MISSING)
    require(default is MISSING or scalar(default), "Invalid field default")

    def test(row):
        x = read(row, path)
        return compare(default if x is MISSING else x, op, target)
    return test


def valid_text(s):
    return isinstance(s, str) and s.strip() and s.isprintable() and '|' not in s and len(s.encode()) <= 1024


def reason_formatter(spec, paths):
    text = spec['reason']
    require(valid_text(text), "Unsafe or empty reason")
    plain = TOKEN.sub('', text)
    require('{' not in plain and '}' not in plain, "Invalid reason braces")
    names = {name: field_path(name) for name in TOKEN.findall(text)}
    paths.update(names.values())
    allowed = spec.get('allowed_values', {})
    require(type(allowed) is dict and allowed.keys() <= names.keys(), "Unknown reason placeholder")
    for values in allowed.values():
        require(type(values) is list and values and all(scalar(v) for v in values), "Invalid allowed_values")
    fallback = spec.get('fallback_reason', '')
    if 'fallback_reason' in spec:
        require(valid_text(fallback) and not set('{}').intersection(fallback), "Invalid fallback_reason")
    else:
        fallback = None

    def render(row):
        data = {}
        for name, path in names.items():
            value = read(row, path)
            if value is MISSING or not valid_text(str(value)) or (name in allowed and value not in allowed[name]):
                return fallback
            data[name] = str(value)
        out = TOKEN.sub(lambda m: data[m[1]], text)
        return out if valid_text(out) else fallback
    return render


@dataclass(frozen=True)
class Event:
    rule: str
    reason: str
    stamp_ns: int


def expression(spec):
    """Display the already validated predicate. Never evaluate text from the UI."""
    for mode in ('all', 'any'):
        if mode in spec:
            sep = ' AND ' if mode == 'all' else ' OR '
            return '(' + sep.join(expression(x) for x in spec[mode]) + ')'
    field = spec['field']
    if 'default' in spec:
        field += ' ?? ' + json.dumps(spec['default'])
        field = '(' + field + ')'
    return field + ' ' + spec['operator'] + ' ' + json.dumps(spec['value'])


class Rule:
    def __init__(self, cfg):
        keys(cfg, ['name','source','conditions','trigger'], ['enabled','clear_when'])
        self.name = cfg['name']
        require(isinstance(self.name,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,63}', self.name), "Invalid rule name")
        self.enabled = cfg.get('enabled', True)
        require(type(self.enabled) is bool, "enabled must be boolean")
        src, trig = cfg['source'], cfg['trigger']
        keys(src, ['topic','type'], ['max_age_ms','diagnostic_name','required_integers','reliability'])
        self.topic, self.kind = src['topic'], src['type']
        require(isinstance(self.topic,str) and re.fullmatch(r'(?:/[a-zA-Z_][a-zA-Z0-9_]*)+', self.topic)
                and not self.topic.startswith('/snap/event_recorder/'), "Invalid or recursive source topic")
        require(isinstance(self.kind,str) and re.fullmatch(r'[a-z][a-z0-9_]*/msg/[A-Z][a-zA-Z0-9_]*',self.kind),
                "Expected package/msg/Message")
        self.reliability = src.get('reliability', 'best_effort')
        require(self.reliability in ('best_effort', 'reliable'), "Invalid source reliability")
        self.diagnostic = src.get('diagnostic_name')
        if self.kind == DIAG:
            require(valid_text(self.diagnostic), "Set diagnostic_name to the exact status name")
        else:
            require('diagnostic_name' not in src and 'required_integers' not in src, "Diagnostic options require DiagnosticArray")
        self.required = src.get('required_integers', [])
        require(isinstance(self.required,list) and all(isinstance(f,str) and f.isidentifier() for f in self.required),
                "Invalid required_integers")
        age = src.get('max_age_ms', 1000)
        require(type(age) is int and 1 <= age <= 60000, "Invalid max_age_ms")
        self.age_ns = age*1_000_000
        self.paths = set()
        self.alarm = predicate(cfg['conditions'], self.paths)
        self.reset = predicate(cfg['clear_when'], self.paths) if 'clear_when' in cfg else lambda row: True
        keys(trig, ['reason'], ['mode','clear_samples','allowed_values','fallback_reason'])
        require(trig.get('mode','rising_edge') == 'rising_edge', "Only rising_edge supported")
        self.limit = trig.get('clear_samples', 1)
        require(type(self.limit) is int and 1 <= self.limit <= 10000, "Invalid clear_samples")
        self.reason = reason_formatter(trig, self.paths)
        self.condition_text = expression(cfg['conditions'])
        self.clear_text = expression(cfg['clear_when']) if 'clear_when' in cfg else ''
        self.last_hit_ns = None
        self.stamp = 0
        self.active = None
        self.clear_count = self.samples = self.invalid = self.skipped = 0

    def observe(self, message, now_ns):
        if not self.enabled:
            return
        header = getattr(message,'header',None)
        stamp = now_ns
        if header is not None:
            ts = getattr(header, 'stamp', None)
            if not hasattr(ts, 'sec') or not hasattr(ts, 'nanosec'):
                self.invalid += 1
                return
            stamp = ts.sec * 10**9 + ts.nanosec
        if stamp <= self.stamp or abs(now_ns-stamp) > self.age_ns:
            self.skipped += 1
            return
        row = message
        if self.diagnostic:
            entries = [s for s in message.status if s.name == self.diagnostic]
            if len(entries) != 1:
                self.invalid += 1
                return
            row = {v.key:v.value for v in entries[0].values}
            if len(row) != len(entries[0].values):
                self.invalid += 1
                return
            try:
                for key in self.required:
                    int(row[key])
            except (KeyError,ValueError):
                self.clear_count = 0
                self.invalid += 1
                return
        alarm = self.alarm(row)
        if alarm is None:
            self.invalid += 1
            self.clear_count = 0
            return
        self.samples += 1
        self.stamp = stamp
        if alarm:
            fire = self.active is False
            self.active = True
            self.clear_count = 0
            if fire:
                reason = self.reason(row)
                if reason is None:
                    self.invalid += 1
                    raise RuleError(f"{self.name}: invalid or missing reason field; specify fallback_reason")
                self.last_hit_ns = stamp
                return Event(self.name, reason, stamp)
        elif self.active is None:
            self.active = False
        elif self.reset(row) is True:
            self.clear_count = min(self.limit, self.clear_count+1)
            if self.clear_count >= self.limit:
                self.active = False
        else:
            self.clear_count = 0


def parse_rules(raw, *, bridge_domain=None, default_domain=0):
    require(len(raw) <= 65536, "Rule file exceeds 64 KiB")
    try:
        data = yaml.load(raw, Loader=StrictLoader)
    except (yaml.YAMLError, TypeError, RecursionError, OverflowError, ValueError) as exc:
        raise RuleError(str(exc)) from exc
    keys(data, ['version','rules'], ['ros_domain_id'])
    require(type(data['version']) is int and data['version']==2, "Expected version 2")
    domain = data.get('ros_domain_id', bridge_domain if bridge_domain is not None else default_domain)
    if bridge_domain is not None:
        require(domain == bridge_domain, "Remove ros_domain_id to follow the bridge domain")
    require(type(domain) is int and 0 <= domain <= 232, "Invalid ROS domain")
    require(isinstance(data['rules'],list) and 1 <= len(data['rules']) <= 32, "Expected 1–32 rules")
    rules, names, types = [], set(), {}
    for entry in data['rules']:
        rule = Rule(entry)
        require(rule.name not in names, "Duplicate rule name")
        names.add(rule.name)
        if rule.enabled:
            signature = (rule.kind, rule.reliability)
            require(types.setdefault(rule.topic, signature) == signature, "Conflicting source type or reliability")
            rules.append(rule)
    return domain, rules


def load(path):
    with Path(path).expanduser().open('rb') as stream:
        return parse_rules(stream.read(65537))
