import streamlit as st
import csv
import random
import io
import zipfile
from datetime import datetime
from collections import defaultdict

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="TRA Racing Season Manager", page_icon="🏇", layout="centered")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Source+Sans+3:wght@300;400;600&display=swap');

html, body, [class*="css"] { font-family: 'Source Sans 3', sans-serif; }

.stApp {
    background: linear-gradient(160deg, #0e1a0f 0%, #1a2e1b 50%, #0e1a0f 100%);
}
.hero { text-align: center; padding: 2.2rem 0 1.2rem 0; }
.hero h1 {
    font-family: 'Playfair Display', serif;
    font-size: 2.4rem; color: #c9a84c; margin: 0; letter-spacing: 0.02em;
}
.hero p { color: #7a9e7e; font-size: 0.95rem; margin-top: 0.3rem;
          font-weight: 300; letter-spacing: 0.05em; text-transform: uppercase; }
.section-label {
    font-family: 'Playfair Display', serif; color: #c9a84c;
    font-size: 1.05rem; margin: 1.6rem 0 0.3rem 0;
    border-bottom: 1px solid #2a4a2e; padding-bottom: 0.35rem;
}
.log-box {
    background: #0d1f0e; border: 1px solid #2a4a2e;
    border-left: 4px solid #c9a84c; border-radius: 6px;
    padding: 0.9rem 1.1rem; font-family: 'Courier New', monospace;
    font-size: 0.82rem; color: #7ec87e; white-space: pre-wrap;
    max-height: 320px; overflow-y: auto;
}
.tc-box {
    background: #1a1000; border: 1px solid #c9a84c;
    border-radius: 8px; padding: 1rem 1.2rem; margin: 0.8rem 0;
}
.tc-box h3 { font-family: 'Playfair Display', serif; color: #c9a84c;
             font-size: 1.1rem; margin: 0 0 0.5rem 0; }
.tc-box p  { color: #d4b86a; font-size: 0.9rem; margin: 0.2rem 0; }
.tie-warn  { color: #ff9944; font-weight: 600; font-size: 0.85rem; }
.stButton > button {
    background: #c9a84c !important; color: #0e1a0f !important;
    font-family: 'Source Sans 3', sans-serif !important;
    font-weight: 600 !important; border: none !important;
    border-radius: 8px !important; padding: 0.55rem 1.8rem !important;
}
.stButton > button:hover { background: #a8893a !important; }
[data-testid="stDownloadButton"] > button {
    background: #1e4a22 !important; color: #7ec87e !important;
    border: 1px solid #3a6a3e !important; border-radius: 8px !important;
    font-family: 'Source Sans 3', sans-serif !important; font-weight: 600 !important;
}
[data-testid="stFileUploader"] {
    background: #0d1f0e; border: 1px dashed #3a6a3e; border-radius: 8px; padding: 0.4rem;
}
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════════════
# CONSTANTS
# ══════════════════════════════════════════════════════════════════════════════

GRADE_ORDER = ["AR", "UN", "G3", "G2", "G1", "TC"]

GRADE_LABELS = {
    "AR": "Allowance", "UN": "Ungraded",
    "G3": "Grade III", "G2": "Grade II",
    "G1": "Grade I",  "TC": "Triple Crown"
}

EARNINGS = {
    "G1": {1: 30000, 2: 25000, 3: 20000, 4: 15000, 5: 10000},
    "G2": {1: 18000, 2: 15000, 3: 12000, 4:  9000, 5:  6000},
    "G3": {1:  9000, 2:  7500, 3:  6000, 4:  4500, 5:  3000},
    "UN": {1:  3000, 2:  2500, 3:  2000, 4:  1500, 5:  1000},
    "AR": {1:  1000, 2:   800, 3:   600, 4:   400, 5:   200},
    "TC": {1: 45000, 2: 37500, 3: 30000, 4: 22500, 5: 15000},
}

TOKEN_POINTS = {
    "G1": {1: 10, 2: 8, 3: 6},
    "G2": {1:  8, 2: 6, 3: 4},
    "G3": {1:  6, 2: 4, 3: 2},
    "UN": {1:  4, 2: 2, 3: 1},
}

EARNINGS_HEADER = {
    "G1": "GRADE I WINNINGS\n1st - $30,000  2nd - $25,000  3rd - $20,000  4th - $15,000  5th - $10,000",
    "G2": "GRADE II WINNINGS\n1st - $18,000  2nd - $15,000  3rd - $12,000  4th - $9,000  5th - $6,000",
    "G3": "GRADE III WINNINGS\n1st - $9,000  2nd - $7,500  3rd - $6,000  4th - $4,500  5th - $3,000",
    "UN": "UNGRADED STAKES WINNINGS\n1st - $3,000  2nd - $2,500  3rd - $2,000  4th - $1,500  5th - $1,000",
    "AR": "ALLOWANCE RACE WINNINGS\n1st - $1,000  2nd - $800  3rd - $600  4th - $400  5th - $200",
    "TC": "TRIPLE CROWN WINNINGS\n1st - $45,000  2nd - $37,500  3rd - $30,000  4th - $22,500  5th - $15,000",
}

# ══════════════════════════════════════════════════════════════════════════════
# PARSING HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def parse_class_code(class_num):
    """Extract grade letter from class number like '1A', '6D', '12A'."""
    letters = ''.join(c for c in class_num if c.isalpha()).upper()
    return letters if letters else None

def grade_from_letter(letter):
    mapping = {'A': 'G1', 'B': 'G2', 'C': 'G3', 'D': 'UN', 'E': 'AR'}
    return mapping.get(letter.upper(), 'UN')

def parse_classlist(text):
    """Parse classlist text → list of (class_num, full_name, grade_code, gender_code)."""
    classes = []
    for line in text.splitlines():
        line = line.strip()
        if not line or '.' not in line:
            continue
        dot = line.index('.')
        class_num = line[:dot].strip()
        rest = line[dot+1:].strip()

        # grade/gender suffix after last dot
        grade_code = None
        gender_code = "OPEN"
        if '.' in rest:
            parts = rest.rsplit('.', 1)
            full_name = parts[0].strip()
            suffix = parts[1].strip().upper()
            # suffix may be "G1", "G2", "G3", "UN", "AR", "TC"
            grade_code = suffix
        else:
            full_name = rest

        if grade_code is None:
            letter = parse_class_code(class_num)
            grade_code = grade_from_letter(letter) if letter else 'UN'

        # gender from class name
        name_upper = full_name.upper()
        if 'CSG' in name_upper or ' CG' in name_upper:
            gender_code = 'M'
        elif 'SG' in name_upper and 'CSG' not in name_upper:
            gender_code = 'M'
        elif ' F.' in name_upper or name_upper.endswith(' F') or '3YO F' in name_upper or '4YO+ F' in name_upper:
            gender_code = 'F'
        elif ' FM' in name_upper or 'FILLIES' in name_upper or 'MARES' in name_upper or ' M.' in name_upper or name_upper.endswith(' M') or '4YO+ M' in name_upper or '3YO+ M' in name_upper or '3YO M' in name_upper:
            gender_code = 'F'
        elif 'OPEN GENDER' in name_upper or 'OPEN' in name_upper:
            gender_code = 'OPEN'
        else:
            gender_code = 'OPEN'

        classes.append({
            'class_num': class_num,
            'full_name': full_name,
            'grade_code': grade_code,
            'gender_code': gender_code,
        })
    return classes

def parse_entries(text):
    """Parse entries text → list of dicts."""
    entries = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split('/')]
        if len(parts) != 4:
            continue
        entries.append({
            'horse_name': parts[0],
            'owner':      parts[1],
            'horse_id':   parts[2],
            'class_num':  parts[3],
        })
    return entries

def parse_roster(text):
    """Parse roster CSV → dict of horse_id → {horse_name, gender (M/F)}."""
    roster = {}
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        hid = str(row.get('HorseID', row.get('horse_id', ''))).strip()
        name = str(row.get('HorseName', row.get('horse_name', ''))).strip()
        raw_gender = str(row.get('Gender', row.get('gender', ''))).strip().lower()
        gender = 'F' if raw_gender == 'mare' else 'M'
        if hid:
            roster[hid] = {'horse_name': name, 'gender': gender}
    return roster

def parse_schedule(text):
    """Parse schedule CSV → list of show dicts, sorted by date."""
    reader = csv.DictReader(io.StringIO(text))
    shows = list(reader)
    # sort by date field
    def sort_key(s):
        try:
            return datetime.strptime(s['date'].strip(), '%Y-%m-%d')
        except:
            return datetime.min
    shows.sort(key=sort_key)
    return shows

def get_show_month(date_str):
    try:
        d = datetime.strptime(date_str.strip(), '%Y-%m-%d')
        return (d.year, d.month)
    except:
        return (0, 0)

# ══════════════════════════════════════════════════════════════════════════════
# PROMOTION LOGIC
# ══════════════════════════════════════════════════════════════════════════════

def next_grade(current_grade):
    """Return the next grade up, or stay at G1."""
    order = ["AR", "UN", "G3", "G2", "G1"]
    if current_grade in ("G1", "TC"):
        return "G1"
    try:
        idx = order.index(current_grade)
        return order[min(idx + 1, len(order) - 1)]
    except ValueError:
        return current_grade

def apply_promotions(results_by_horse, horse_grades):
    """
    results_by_horse: dict of horse_id → list of (place, grade_code) this show
    horse_grades: dict of horse_id → current grade string
    Returns updated horse_grades dict.
    """
    updated = dict(horse_grades)
    for hid, race_results in results_by_horse.items():
        for place, grade_code in race_results:
            if place <= 3 and grade_code in ("G2", "G1", "TC"):
                updated[hid] = "G1"
            elif place <= 3 and grade_code in ("AR", "UN", "G3"):
                updated[hid] = next_grade(grade_code)
    return updated

# ══════════════════════════════════════════════════════════════════════════════
# RACE PROCESSING
# ══════════════════════════════════════════════════════════════════════════════

def assign_horses_to_classes(entries, classes, roster, horse_grades, tc_excluded_ids=None):
    """
    Match each entry to its declared class_num.
    Returns dict of class_num → list of horse dicts.
    """
    if tc_excluded_ids is None:
        tc_excluded_ids = set()

    class_map = {c['class_num']: c for c in classes}
    buckets = defaultdict(list)

    for e in entries:
        hid = e['horse_id']
        if hid in tc_excluded_ids:
            continue
        cn = e['class_num']
        if cn not in class_map:
            continue
        horse_info = roster.get(hid, {})
        buckets[cn].append({
            'horse_id':   hid,
            'horse_name': e['horse_name'],
            'owner':      e['owner'],
            'gender':     horse_info.get('gender', 'OPEN'),
        })

    return buckets

def run_show(show, classes, entries, roster, horse_grades, tc_excluded_ids=None):
    """
    Run a single show. Returns:
      - results_txt, b_txt, c_txt  (file contents as strings)
      - promotions dict (horse_id → new_grade)
      - tokens_earned dict (horse_id → tokens earned this show)
      - log lines list
    """
    if tc_excluded_ids is None:
        tc_excluded_ids = set()

    show_id   = show['show_id']
    show_name = show['show_name']
    show_date = show['date']
    show_host = show.get('host', 'HFSHC')

    buckets = assign_horses_to_classes(entries, classes, roster, horse_grades, tc_excluded_ids)

    # Collect which grades appear for prize header
    grades_present = set()
    for cls in classes:
        if cls['class_num'] in buckets and buckets[cls['class_num']]:
            grades_present.add(cls['grade_code'])

    # Build results header
    results_lines = [
        show_name,
        show_date,
        f"Host:  {show_host}",
        "Results by SCARAB_2.0",
        "",
    ]
    for g in ["TC", "G1", "G2", "G3", "UN", "AR"]:
        if g in grades_present:
            results_lines.append(EARNINGS_HEADER[g])
    results_lines.append("")

    b_lines = []
    c_lines = []
    log = []

    results_by_horse = defaultdict(list)
    tokens_earned = defaultdict(int)

    for cls in classes:
        cn = cls['class_num']
        horses = buckets.get(cn, [])
        if not horses:
            continue

        random.shuffle(horses)
        grade = cls['grade_code']
        full_name = cls['full_name']
        grade_label = GRADE_LABELS.get(grade, grade)
        n = len(horses)

        # Results file
        results_lines.append(f"{cn}. {full_name} - {grade_label}   ({n} Entrants)")
        for place, h in enumerate(horses, 1):
            results_lines.append(f" {place}   {h['horse_name']} ({h['owner']})")
        results_lines.append("")

        # B file (tab-separated)
        b_lines.append(f"{show_id}\t{cn}\t{full_name}\t{grade}\t{n}")

        # C file + track results per horse
        earning_table = EARNINGS.get(grade, {})
        for place, h in enumerate(horses, 1):
            earnings = earning_table.get(place, 0)
            c_lines.append(f"{show_id}\t{cn}\t{h['horse_id']}\t{h['horse_name']}\t{h['owner']}\t{place}\t0\t{earnings}")
            results_by_horse[h['horse_id']].append((place, grade))
            if place <= 3 and grade in TOKEN_POINTS:
                tokens_earned[h['horse_id']] += TOKEN_POINTS[grade].get(place, 0)

        log.append(f"  ✓  {cn} — {full_name} ({n} entrants)")

    # Compute promotions
    new_grades = apply_promotions(results_by_horse, horse_grades)
    promotions = {hid: new_grades[hid] for hid in new_grades
                  if new_grades.get(hid) != horse_grades.get(hid)}

    results_txt = "\n".join(results_lines)
    b_txt       = "\n".join(b_lines)
    c_txt       = "\n".join(c_lines)

    return results_txt, b_txt, c_txt, new_grades, promotions, tokens_earned, log

# ══════════════════════════════════════════════════════════════════════════════
# SESSION STATE INIT
# ══════════════════════════════════════════════════════════════════════════════

def init_state():
    defaults = {
        'phase': 'upload',          # upload → running → tc_pause → resuming → done
        'schedule': [],
        'roster': {},
        'classlist_lookup': {},
        'entries_lookup': {},
        'horse_grades': {},         # horse_id → current grade string
        'cumulative_tokens': {},    # horse_id → total tokens
        'output_files': {},         # filename → content
        'current_show_idx': 0,
        'tc_months': set(),         # set of (year, month) tuples
        'tc_excluded_ids': set(),   # horse IDs sitting out during TC
        'tc_cutoff_idx': None,      # index in schedule where TC pause happens
        'tc_horse_list': [],        # ranked list for display at pause
        'log_lines': [],
        'num_tc_spots': 15,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()

# ══════════════════════════════════════════════════════════════════════════════
# UI
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<div class="hero">
    <h1>🏇 TRA Racing Season Manager</h1>
    <p>Progressive grading &bull; Token tracking &bull; Triple Crown management</p>
</div>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# PHASE: UPLOAD
# ─────────────────────────────────────────────────────────────────────────────
if st.session_state.phase == 'upload':

    st.markdown('<div class="section-label">Step 1 — Upload Season Files</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        roster_file   = st.file_uploader("Horse Roster (CSV)", type=["csv"],
                            help="Columns: HorseID, HorseName, Gender (Mare/Stallion/Gelding)")
        schedule_file = st.file_uploader("Season Schedule (CSV)", type=["csv"],
                            help="Columns: show_id, show_name, date, host, is_tc, tc_cutoff_before, entries_file, classlist_file")
    with col2:
        entry_files   = st.file_uploader("All Entry Files (TXT)", type=["txt"],
                            accept_multiple_files=True)
        class_files   = st.file_uploader("All Class List Files (TXT)", type=["txt"],
                            accept_multiple_files=True)

    with st.expander("📋 File format reference"):
        st.markdown("""
**Schedule CSV** — required columns:
```
show_id, show_name, date, host, is_tc, tc_cutoff_before, entries_file, classlist_file
```
- `date` format: `YYYY-MM-DD`
- `is_tc`: `yes` if this show is a Triple Crown leg, otherwise leave blank
- `tc_cutoff_before`: `yes` on the show where the season should **pause** for TC selection (the show right before TC Leg 1). Leave blank for all other shows.

**Roster CSV:**
```
HorseID, HorseName, Gender
43534, Goosebumps, Mare
42659, Bedivere, Gelding
```

**Entry files & class list files** — same format as before. Filenames must match what's listed in the schedule CSV.
        """)

    st.markdown('<div class="section-label">Step 2 — Configure</div>', unsafe_allow_html=True)
    num_spots = st.number_input("Number of TC spots (top N horses by tokens)",
                                min_value=1, max_value=50, value=15)

    st.markdown('<div class="section-label">Step 3 — Start</div>', unsafe_allow_html=True)

    if st.button("▶  Load Files & Start Season"):
        errors = []
        if not roster_file:   errors.append("Horse Roster CSV is missing")
        if not schedule_file: errors.append("Season Schedule CSV is missing")
        if not entry_files:   errors.append("No entry files uploaded")
        if not class_files:   errors.append("No class list files uploaded")

        if errors:
            for e in errors:
                st.error(f"⚠️  {e}")
        else:
            roster  = parse_roster(roster_file.read().decode("utf-8"))
            schedule = parse_schedule(schedule_file.read().decode("utf-8"))
            entry_lookup = {f.name: f.read().decode("utf-8") for f in entry_files}
            class_lookup = {f.name: f.read().decode("utf-8") for f in class_files}

            # Initialise horse grades from roster — everyone starts at AR
            horse_grades = {hid: "AR" for hid in roster}

            # Find TC months (all months containing an is_tc show)
            tc_months = set()
            for show in schedule:
                if str(show.get('is_tc', '')).strip().lower() == 'yes':
                    tc_months.add(get_show_month(show['date']))

            # Find cutoff index
            tc_cutoff_idx = None
            for i, show in enumerate(schedule):
                if str(show.get('tc_cutoff_before', '')).strip().lower() == 'yes':
                    tc_cutoff_idx = i
                    break

            st.session_state.update({
                'phase': 'running',
                'schedule': schedule,
                'roster': roster,
                'classlist_lookup': class_lookup,
                'entries_lookup': entry_lookup,
                'horse_grades': horse_grades,
                'cumulative_tokens': defaultdict(int),
                'output_files': {},
                'current_show_idx': 0,
                'tc_months': tc_months,
                'tc_excluded_ids': set(),
                'tc_cutoff_idx': tc_cutoff_idx,
                'tc_horse_list': [],
                'log_lines': [],
                'num_tc_spots': num_spots,
            })
            st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# PHASE: RUNNING
# ─────────────────────────────────────────────────────────────────────────────
elif st.session_state.phase == 'running':
    schedule   = st.session_state.schedule
    idx        = st.session_state.current_show_idx
    total      = len(schedule)

    st.markdown('<div class="section-label">Season Progress</div>', unsafe_allow_html=True)
    st.progress(idx / total, text=f"Show {idx} of {total} complete")

    # Check if we've hit the TC cutoff pause point
    if (st.session_state.tc_cutoff_idx is not None and
            idx == st.session_state.tc_cutoff_idx):
        st.session_state.phase = 'tc_pause'
        st.rerun()

    # Check if all done
    if idx >= total:
        st.session_state.phase = 'done'
        st.rerun()

    show = schedule[idx]
    show_month = get_show_month(show['date'])
    is_tc_show = str(show.get('is_tc', '')).strip().lower() == 'yes'

    entries_filename  = show.get('entries_file', '').strip()
    classlist_filename = show.get('classlist_file', '').strip()

    # Determine TC exclusions for this show's month
    tc_excluded = set()
    if show_month in st.session_state.tc_months:
        tc_excluded = st.session_state.tc_excluded_ids

    entries_text  = st.session_state.entries_lookup.get(entries_filename, '')
    classlist_text = st.session_state.classlist_lookup.get(classlist_filename, '')

    if not entries_text or not classlist_text:
        missing = []
        if not entries_text:  missing.append(entries_filename)
        if not classlist_text: missing.append(classlist_filename)
        st.error(f"⚠️  Missing files: {', '.join(missing)}")
        if st.button("Skip this show and continue"):
            st.session_state.current_show_idx += 1
            st.rerun()
    else:
        entries = parse_entries(entries_text)
        classes = parse_classlist(classlist_text)

        results_txt, b_txt, c_txt, new_grades, promotions, tokens_earned, log = run_show(
            show, classes, entries,
            st.session_state.roster,
            st.session_state.horse_grades,
            tc_excluded_ids=tc_excluded,
        )

        # Store output files
        safe_name = show['show_name'].replace(' ', '_')
        st.session_state.output_files[f"{show['show_id']}_{safe_name}_RESULTS.txt"] = results_txt
        st.session_state.output_files[f"{show['show_id']}_B.txt"] = b_txt
        st.session_state.output_files[f"{show['show_id']}_C.txt"] = c_txt

        # Update grades and tokens
        st.session_state.horse_grades = new_grades
        for hid, pts in tokens_earned.items():
            st.session_state.cumulative_tokens[hid] = \
                st.session_state.cumulative_tokens.get(hid, 0) + pts

        # Log
        tc_note = " [TC SHOW]" if is_tc_show else ""
        excl_note = f" ({len(tc_excluded)} TC horses excluded)" if tc_excluded else ""
        st.session_state.log_lines.append(
            f"[{idx+1}/{total}] {show['show_name']} ({show['date']}){tc_note}{excl_note}"
        )
        for l in log:
            st.session_state.log_lines.append(l)
        if promotions:
            roster = st.session_state.roster
            for hid, new_g in promotions.items():
                hname = roster.get(hid, {}).get('horse_name', hid)
                st.session_state.log_lines.append(
                    f"  ↑  {hname} promoted to {GRADE_LABELS[new_g]}"
                )

        st.session_state.current_show_idx += 1

    # Show log so far
    if st.session_state.log_lines:
        st.markdown('<div class="section-label">Log</div>', unsafe_allow_html=True)
        log_html = "\n".join(st.session_state.log_lines[-60:])
        st.markdown(f'<div class="log-box">{log_html}</div>', unsafe_allow_html=True)

    st.rerun()

# ─────────────────────────────────────────────────────────────────────────────
# PHASE: TC PAUSE
# ─────────────────────────────────────────────────────────────────────────────
elif st.session_state.phase == 'tc_pause':

    st.markdown('<div class="section-label">🏆 Triple Crown Selection Pause</div>',
                unsafe_allow_html=True)

    roster   = st.session_state.roster
    tokens   = st.session_state.cumulative_tokens
    n_spots  = st.session_state.num_tc_spots

    # Build ranked list
    all_horses = [(hid, tokens.get(hid, 0)) for hid in roster]
    all_horses.sort(key=lambda x: -x[1])

    # Find cutoff token value (handle ties at bubble)
    if len(all_horses) >= n_spots:
        cutoff_tokens = all_horses[n_spots - 1][1]
        # Check if there are ties right at the bubble
        bubble_horses = [(hid, t) for hid, t in all_horses if t == cutoff_tokens]
        spots_before_bubble = sum(1 for _, t in all_horses if t > cutoff_tokens)
        tie_at_bubble = len(bubble_horses) > (n_spots - spots_before_bubble)
    else:
        cutoff_tokens = 0
        tie_at_bubble = False

    st.markdown(f"""
<div class="tc-box">
<h3>Token Leaderboard — Top {n_spots} Spots</h3>
<p>Review the rankings below and confirm who enters the Triple Crown.</p>
</div>
""", unsafe_allow_html=True)

    # Display leaderboard
    rows = []
    for rank, (hid, tok) in enumerate(all_horses[:n_spots + 5], 1):
        hname = roster.get(hid, {}).get('horse_name', hid)
        grade = GRADE_LABELS.get(st.session_state.horse_grades.get(hid, 'AR'), '')
        marker = ""
        if rank <= n_spots:
            marker = "✅"
        if rank == n_spots and tie_at_bubble:
            marker = "⚠️ TIE"
        rows.append(f"{'─'*2} #{rank:>2}  {marker:<6}  {tok:>4} tokens   {hname} ({grade})")

    leaderboard_text = "\n".join(rows)
    st.markdown(f'<div class="log-box">{leaderboard_text}</div>', unsafe_allow_html=True)

    if tie_at_bubble:
        tied_names = [roster.get(hid, {}).get('horse_name', hid)
                      for hid, t in all_horses if t == cutoff_tokens]
        st.markdown(
            f'<p class="tie-warn">⚠️ Tie at position {n_spots}: '
            f'{", ".join(tied_names)} all have {cutoff_tokens} tokens. '
            f'Please decide manually who fills the remaining spot(s).</p>',
            unsafe_allow_html=True
        )

    st.markdown("**Adjust the TC horse list if needed (one Horse ID per line):**")

    # Default selection: top N, randomising ties at bubble
    auto_selected = []
    for hid, tok in all_horses:
        if len(auto_selected) >= n_spots:
            break
        if tok > cutoff_tokens:
            auto_selected.append(hid)
        elif tok == cutoff_tokens and tie_at_bubble:
            auto_selected.append(hid)  # will let user trim

    default_text = "\n".join(auto_selected)
    tc_input = st.text_area(
        "TC Horse IDs (edit to resolve ties or make adjustments)",
        value=default_text, height=200
    )

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅  Confirm TC Horses & Continue Season"):
            confirmed_ids = set(line.strip() for line in tc_input.splitlines() if line.strip())
            st.session_state.tc_excluded_ids = confirmed_ids
            st.session_state.log_lines.append(
                f"\n🏆 TC PAUSE — {len(confirmed_ids)} horses selected for Triple Crown"
            )
            for hid in confirmed_ids:
                hname = roster.get(hid, {}).get('horse_name', hid)
                st.session_state.log_lines.append(f"   • {hname} ({hid})")
            st.session_state.log_lines.append("")
            st.session_state.phase = 'running'
            st.rerun()
    with col2:
        if st.button("⏭  Skip TC (no exclusions) & Continue"):
            st.session_state.tc_excluded_ids = set()
            st.session_state.phase = 'running'
            st.rerun()

    # Show log
    if st.session_state.log_lines:
        st.markdown('<div class="section-label">Log so far</div>', unsafe_allow_html=True)
        log_html = "\n".join(st.session_state.log_lines[-40:])
        st.markdown(f'<div class="log-box">{log_html}</div>', unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# PHASE: DONE
# ─────────────────────────────────────────────────────────────────────────────
elif st.session_state.phase == 'done':

    st.markdown('<div class="section-label">✅ Season Complete</div>', unsafe_allow_html=True)
    n_files = len(st.session_state.output_files)
    st.success(f"All shows processed — {n_files} files generated.")

    # Final token leaderboard
    st.markdown('<div class="section-label">Final Token Standings</div>', unsafe_allow_html=True)
    roster = st.session_state.roster
    tokens = st.session_state.cumulative_tokens
    all_horses = [(hid, tokens.get(hid, 0)) for hid in roster if tokens.get(hid, 0) > 0]
    all_horses.sort(key=lambda x: -x[1])
    if all_horses:
        rows = []
        for rank, (hid, tok) in enumerate(all_horses[:30], 1):
            hname = roster.get(hid, {}).get('horse_name', hid)
            grade = GRADE_LABELS.get(st.session_state.horse_grades.get(hid, 'AR'), '')
            rows.append(f"#{rank:>2}  {tok:>4} tokens   {hname} — {grade}")
        st.markdown(f'<div class="log-box">{"chr(10)".join(rows)}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="log-box">{chr(10).join(rows)}</div>', unsafe_allow_html=True)

    # Full log
    if st.session_state.log_lines:
        st.markdown('<div class="section-label">Full Season Log</div>', unsafe_allow_html=True)
        log_html = "\n".join(st.session_state.log_lines)
        st.markdown(f'<div class="log-box">{log_html}</div>', unsafe_allow_html=True)

    # Download
    st.markdown('<div class="section-label">Download Results</div>', unsafe_allow_html=True)
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for fname, content in st.session_state.output_files.items():
            zf.writestr(fname, content)
    zip_buf.seek(0)
    date_str = datetime.now().strftime("%Y%m%d")
    st.download_button(
        "⬇  Download All Results (.zip)",
        data=zip_buf,
        file_name=f"season_results_{date_str}.zip",
        mime="application/zip",
    )
    st.caption(f"{n_files} files — results, B files, and C files for every show")

    if st.button("🔄  Start New Season"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()
