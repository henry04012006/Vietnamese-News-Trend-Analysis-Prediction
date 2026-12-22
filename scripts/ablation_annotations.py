"""Phase 7 workbook normalization and review-evidence identity (no detector)."""
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import re

import pandas as pd


WORKBOOK = 'phase7_trend_precision_160_merged_final.xlsx'
KEY = ['object_id', 'onset_date', 'end_date']
DATES = ('onset_date', 'peak_date', 'end_date')
INTEGERS = ('sample_order', 'year', 'duration_days', 'total_burst_articles', 'peak_daily_articles', 'n_sources')
LABELS = ('label_primary', 'label_secondary', 'label_final')
TEXT_EVIDENCE = ('event_name', 'archetype_name', 'cross_branch_confirmed', 'confirmed_links',
                 'sample_article_titles', 'sample_urls')
REQUIRED = {'event_id', 'trend_id', 'sample_pool', 'burst_weight', *DATES, *INTEGERS,
            *LABELS[:2], *TEXT_EVIDENCE}
NORMALIZATION = ('phase7-v1: ISO calendar dates; exact decimal/integral numeric tokens; blank stays blank; '
                 'LF text; no formulas; burst_weight accidentally auto-converted by Excel with dd.mm '
                 'format uses day.month; #,##0 integers are additionally checked as dot-grouped '
                 'display text (three decimal digits); neither is accepted without template and catalog checks')


def text(value):
    return '' if value is None else str(value).replace('\r\n', '\n').replace('\r', '\n')


def number(value, integral=False):
    try:
        n = Decimal(str(value).strip())
        if not n.is_finite() or (integral and n != n.to_integral_value()):
            raise ValueError
        return str(int(n)) if integral else format(n.normalize(), 'f')
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f'Invalid numeric value: {value!r}') from exc


def calendar(value, epoch=None):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and epoch is not None:
        from openpyxl.utils.datetime import from_excel
        value = from_excel(value, epoch=epoch)
    if isinstance(value, datetime):
        if value.time() != time(0):
            raise ValueError(f'Non-midnight date: {value!r}')
        value = value.date()
    if isinstance(value, date):
        return value.isoformat()
    token = text(value).strip()
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', token):
        raise ValueError(f'Expected a calendar date: {value!r}')
    return date.fromisoformat(token).isoformat()


def label(value):
    token = text(value).strip().upper()
    if token in ('', 'CHUA_RO'):
        return token
    token = number(token, integral=True)
    if token not in ('0', '1'):
        raise ValueError(f'Invalid label: {value!r}')
    return token


def normalize(row, epoch=None):
    result = {k: text(v) for k, v in row.items()}
    if any(not result[k].strip() for k in REQUIRED - set(LABELS) - set(TEXT_EVIDENCE)):
        raise ValueError('Partially filled row: missing sample identity or numeric evidence')
    for k in DATES:
        result[k] = calendar(row[k], epoch)
    for k in INTEGERS:
        result[k] = number(row[k], integral=True)
    result['burst_weight'] = number(row['burst_weight'])
    token = result['cross_branch_confirmed'].strip().lower()
    result['cross_branch_confirmed'] = {'1': 'true', '0': 'false'}.get(token, token)
    for k in LABELS:
        if k in row:
            result[k] = label(row[k])
    result['object_id'] = result.pop('event_id').strip()
    if not result['onset_date'] <= result['peak_date'] <= result['end_date']:
        raise ValueError('Episode date order is invalid')
    return result


def validate(rows):
    if not rows:
        raise ValueError('Empty Phase 7 sample')
    df = pd.DataFrame(rows)
    if df.duplicated(KEY).any() or df.sample_order.duplicated().any():
        raise ValueError('Duplicate episode key or sample_order')
    if set(map(int, df.sample_order)) != set(range(1, len(df) + 1)):
        raise ValueError('sample_order must be contiguous, starting at 1')
    for r in rows:
        n = int(r['sample_order'])
        pool = ('top_025' if n <= 25 else 'top_050' if n <= 50 else 'top_100' if n <= 100
                else 'stratified_' + r['year'])
        if r['sample_pool'] != pool:
            raise ValueError(f'Invalid sample_pool at sample_order {n}')
    return df.sort_values('sample_order', key=lambda s: s.astype(int)).reset_index(drop=True)


def load_workbook(path):
    from openpyxl import load_workbook as open_xlsx

    with path.open('rb') as stream:
        wb = open_xlsx(stream, data_only=False)
        try:
            if len(wb.worksheets) != 1:
                raise ValueError('Expected exactly one Phase 7 worksheet')
            sheet = wb.worksheets[0]
            # In normal mode openpyxl derives bounds from stored cells instead of trusting XML dimensions.
            iterator = sheet.iter_rows()
            header = [text(c.value).strip() for c in next(iterator, ())]
            while header and not header[-1]:
                header.pop()
            if '' in header or len(set(header)) != len(header) or not REQUIRED <= set(header):
                raise ValueError('Missing, blank or duplicate Phase 7 headers')
            rows, blanks, conversions = [], 0, []
            for line, cells in enumerate(iterator, 2):
                values = [c.value for c in cells]
                if not any(text(v).strip() for v in values):
                    blanks += 1
                    continue
                try:
                    if any(text(v).strip() for v in values[len(header):]) or any(
                            c.data_type in ('f', 'e') for c in cells):
                        raise ValueError('Content outside header or formula/error cell')
                    values += [None] * max(0, len(header) - len(values))
                    raw = dict(zip(header, values))
                    w = raw['burst_weight']
                    style = cells[header.index('burst_weight')].number_format
                    if (isinstance(w, datetime) and w.time() == time(0)
                            and style.lower() == 'dd.mm'):
                        raw['burst_weight'] = f'{w.day}.{w.month:02d}'
                        conversions.append({'excel_row': line, 'stored_date': w.date().isoformat(),
                                            'displayed_weight': raw['burst_weight']})
                    normalized = normalize(raw, wb.epoch)
                    normalized['event_name_quote_prefix'] = bool(cells[header.index('event_name')].quotePrefix)
                    # Preserve the raw numeric value; the alternate display is evidence, not an automatic repair.
                    if (type(w) in (int, float) and style == '#,##0' and w >= 1000 and w == int(w) and w < 1_000_000):
                        normalized['weight_dot_grouped'] = format(Decimal(int(w)) / 1000, 'f')
                    else:
                        normalized['weight_dot_grouped'] = ''
                    rows.append(normalized)
                except ValueError as exc:
                    raise ValueError(f'{sheet.title}, Excel row {line}: {exc}') from exc
            return validate(rows), {'worksheet': sheet.title, 'blank_rows_skipped': blanks,
                                    'normalization': NORMALIZATION, 'weight_format_conversions': conversions}
        finally:
            wb.close()


def judgment(row):
    a, b, f = (row.get(k, '') for k in LABELS)
    if f in ('0', '1'):
        return int(f), 'adjudicated'
    if 'CHUA_RO' in (a, b, f):
        return None, 'unclear'
    if a and b and a != b:
        return None, 'disagreement'
    if a:
        return int(a), 'primary'
    return None, 'missing_primary'


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                             allow_nan=False).encode('utf-8')).hexdigest()