"""Loss-aware temporal parsing. Never fall back to a machine or creation date."""
import re
from datetime import date, datetime, timedelta, timezone

MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
DATE = re.compile(rf"\b(?:\d{{4}}[-/]\d{{1,2}}[-/]\d{{1,2}}|\d{{1,2}}[/-]\d{{1,2}}[/-]\d{{4}}|"
                  rf"\d{{1,2}} {MONTH} \d{{4}}|{MONTH} \d{{1,2}},? \d{{4}})(?!\d)", re.I)
CLOCK = re.compile(r"(?<![\d:+-])(\d{1,2})(?::(\d\d)(?::(\d\d)(\.\d{1,6})?)?)?"
                   r"\s*(am|pm)?\s*((?:UTC|GMT)(?:[+-]\d\d:?\d\d)?|Z|[+-]\d\d:?\d\d)?(?!\w)",re.I)
APPROX = re.compile(r"\b(?:around|about|approx\w*|roughly|circa|near)\b",re.I)
RANGE = re.compile(r"\s+(?:to|until|through|and|-)\s+|\s*[\u2013\u2014]\s*",re.I)


def day_value(value):
    value = value.replace(",","").replace("/","-")
    for fmt in ("%Y-%m-%d","%d %B %Y","%d %b %Y","%B %d %Y","%b %d %Y"):
        try:
            return datetime.strptime(value,fmt).date().isoformat()
        except ValueError:
            pass
    if re.fullmatch(r"\d{1,2}-\d{1,2}-\d{4}",value):
        a,b,y = map(int,value.split("-"))
        if a <= 12 and b <= 12 and a != b:
            return None
        try:
            return date(y,b,a).isoformat() if a>12 else date(y,a,b).isoformat()
        except ValueError:
            pass
    return None


def utc_zone(label):
    if not label:
        return None
    label = label.upper()
    if label in ("Z","UTC","GMT"):
        return timezone.utc
    match = re.fullmatch(r"(?:UTC|GMT)?([+-])(\d\d):?(\d\d)",label)
    if not match:
        return None
    sign,h,m = match.groups()
    if int(m)>=60 or int(h)>14 or (int(h)==14 and int(m)):
        return None
    return timezone((1 if sign=="+" else -1)*timedelta(hours=int(h),minutes=int(m)))


def temporal(text, day=None, zone=None, intervals=True):
    raw = (text or "").strip()
    result = dict(timestamp_original=raw or None,timestamp_normalized=None,
                  timestamp_precision="missing",timezone=None,time_interval=None,
                  time_status="missing",calendar_date=None)
    if not raw:
        return result
    dm = DATE.search(raw)
    local_day = day_value(dm[0]) if dm else day
    result["calendar_date"] = local_day
    approximate = bool(APPROX.search(raw))
    if intervals:
        parts = RANGE.split(re.sub(r"(?<=\d)-(?=\d\d?:\d\d(?:\s|$))", " - ",raw) if re.match(r"^\d{1,2}:\d{2}-\d{1,2}:\d{2}\s+(?:UTC|GMT)$",raw) else raw)
        if len(parts)==2 and all(re.search(r"\d(?::\d\d|\s*(?:am|pm)\b)",s,re.I) for s in parts):
            right = temporal(parts[1],local_day,zone,False)
            left = temporal(parts[0],local_day,right["timezone"] or zone,False)
            start,end = left["timestamp_normalized"],right["timestamp_normalized"]
            ordered = start and end and datetime.fromisoformat(start)<=datetime.fromisoformat(end)
            result.update(timestamp_precision="interval",time_interval=dict(start=left,end=right),
                          timezone=left["timezone"] if left["timezone"]==right["timezone"] else None,
                          time_status="interval" if ordered and not approximate else "ambiguous")
            return result
    cleaned = raw[:dm.start()]+" "+raw[dm.end():] if dm else raw
    matches = [m for m in CLOCK.finditer(cleaned) if m[2] or m[5]]
    if not matches:
        if dm:
            result.update(timestamp_precision="date",time_status="date_only" if local_day else "ambiguous")
        elif re.search(r"\b(morning|evening|night|noon|yesterday|midnight|afternoon)\b",raw,re.I):
            result.update(timestamp_precision="vague",time_status="ambiguous")
        return result
    m = matches[0]
    h,minute,sec,fraction,ampm,tz = m.groups()
    label = tz or zone
    precision = "fraction" if fraction else "second" if sec else "minute" if minute else "hour"
    result.update(time_status="ambiguous",timestamp_precision=precision,timezone=label)
    if approximate:
        result.update(timestamp_precision="approximate_"+precision,time_status="approximate")
        return result
    if len(matches)!=1 or not local_day or not utc_zone(label):
        return result
    if re.match(r"\s*(?:[A-Z]{2,5}\b|[+-]\d)",cleaned[m.end():]):
        return result
    hour = int(h)
    if ampm:
        if not 1<=hour<=12:
            return result
        hour = hour%12 + (12 if ampm.lower()=="pm" else 0)
    try:
        dt = datetime.fromisoformat(local_day).replace(hour=hour,minute=int(minute or 0),second=int(sec or 0),
             microsecond=int((fraction or ".")[1:].ljust(6,"0")),tzinfo=utc_zone(label)).astimezone(timezone.utc)
    except (ValueError,OverflowError):
        return result
    result.update(timestamp_normalized=dt.isoformat(),time_status="normalized")
    return result


def stamp(text):
    """Select the exact temporal expression, excluding identifiers and amounts."""
    matches = [m for m in CLOCK.finditer(text) if m[2] or m[5]]
    if not matches:
        dm = DATE.search(text) or re.search(r"\b(morning|evening|night|noon|yesterday|midnight|afternoon)\b",text,re.I)
        return dm[0] if dm else None
    start,end = matches[0].start(),matches[-1].end()
    unknown = re.match(r"\s*([A-Z]{2,5})\b",text[end:])
    if unknown and not matches[-1][6]:
        end += unknown.end()
    dm = DATE.search(text)
    if dm:
        start,end = min(start,dm.start()),max(end,dm.end())
    qualifier = APPROX.search(text[:start])
    return text[qualifier.start() if qualifier else start:end].strip()
