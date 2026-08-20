import re
from typing import List, Dict

EVENT_RX = re.compile(
    r"""\{\s*(?P<pre>.*?)\s*\}\s*
         (?P<evt>[A-Za-z_]\w*(?:\([^)]*\))?)\s*
         \{\s*(?P<post>.*?)\s*\}
    """,
    re.X,
)

def _split_event(evt: str):
    m = re.match(r'^([A-Za-z_]\w*)(?:\(([^)]*)\))?$', evt.strip())
    if not m:
        return evt.strip(), []
    name = m.group(1)
    args = [] if m.group(2) in (None, "") else [a.strip() for a in m.group(2).split(",")]
    return name, args

def _dedup_event_from_pre(pre: str, evt_name: str) -> str:
    """把 pre 按 and 切分，去掉与事件同名的谓词（带不带参数都去掉），再用 ' and ' 拼回。"""
    if not pre.strip():
        return pre
    parts = [p.strip() for p in re.split(r'\band\b', pre)]
    kept = []
    for p in parts:
        # 匹配 evt_name 或 evt_name(...)
        if re.fullmatch(rf'{evt_name}(?:\([^)]*\))?', p):
            continue
        if p: kept.append(p)
    return ' and '.join(kept)

def _attach_dropped_arg_if_needed(post: str, evt_args: List[str]) -> str:
    """若后件里有裸 'dropped' 且事件至少一个参数，则补成 dropped(first_arg)。"""
    if not evt_args:
        return post
    # 仅替换作为独立原子谓词的 dropped
    return re.sub(r'\bdropped\b', f'dropped({evt_args[0]})', post)

def transform_effects(effects: List[str]) -> Dict[str, str]:
    """去掉重复事件名，生成 'event(args) and pre_without_event implies post'"""
    result = {}
    for line in effects:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = EVENT_RX.match(line)
        if not m:
            continue

        pre, evt_full, post = m.group("pre"), m.group("evt"), m.group("post")
        evt_name, evt_args = _split_event(evt_full)

        pre_clean = _dedup_event_from_pre(pre, evt_name)
        lhs = evt_full if not pre_clean else f"{evt_full} and {pre_clean}"

        post_fixed = _attach_dropped_arg_if_needed(post, evt_args)

        result[evt_name] = f"{lhs} implies {post_fixed}"
    return result





