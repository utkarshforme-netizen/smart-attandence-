"""
===============================================================================
File Name    : sasrp.py
Project      : Smart Attendance & Shortage Risk Predictor (SASRP)
Course       : 2026CSAE100 - Computational Thinking and Programming
Institution  : Bennett University, Greater Noida (B.Tech CSE, Section CSE-1/S3)
Team Members : Pranjal Sharma (S26CSEU0195) - Team Lead
               Vansh Rathore (S26CSEU0196)
               Utkarsh Sisodiya (S26CSEU0198)
               Aryadev Mishra (S26CSEU0199)
Date         : November 30, 2026
Description  : CLI attendance tracker with CSV persistence, exact integer
               recovery/skip prediction, risk ranking, and report export.
===============================================================================
"""

import csv
from datetime import datetime
import os

# Immutable configuration tuples
CSV_FILE = "attendance_records.csv"
REPORT_FILE = "sasrp_report.txt"
CSV_FIELDS = ("code", "name", "attended", "conducted")
THRESHOLDS = (75, 5)  # (mandatory_min_pct, warning_band_margin_pct)


def load_records(filepath=CSV_FILE):
    """Load subject attendance records from CSV; skip malformed rows safely."""
    records = []
    seen_codes = set()

    if not os.path.exists(filepath):
        return records, seen_codes

    try:
        with open(filepath, mode="r", newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None or not set(CSV_FIELDS).issubset(reader.fieldnames):
                print("[WARN] CSV header mismatch. Starting with an empty record set.")
                return records, seen_codes

            for row_num, row in enumerate(reader, start=2):
                try:
                    code = row["code"].strip().upper()
                    name = row["name"].strip()
                    attended = int(row["attended"])
                    conducted = int(row["conducted"])

                    if not code or not name or attended < 0 or conducted < 0 or attended > conducted:
                        raise ValueError("Invalid domain values")
                    if code in seen_codes:
                        continue

                    records.append({
                        "code": code,
                        "name": name,
                        "attended": attended,
                        "conducted": conducted,
                    })
                    seen_codes.add(code)
                except (ValueError, KeyError, AttributeError):
                    print(f"[WARN] Skipped corrupted row {row_num} in {filepath}.")
    except OSError as exc:
        print(f"[ERROR] Unable to read {filepath}: {exc}")

    return records, seen_codes


def save_records(records, filepath=CSV_FILE):
    """Write all subject records cleanly to CSV."""
    try:
        with open(filepath, mode="w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(records)
        return True
    except OSError as exc:
        print(f"[ERROR] Failed to save {filepath}: {exc}")
        return False


def calculate_metrics(attended, conducted, threshold_pct=THRESHOLDS[0], warn_margin=THRESHOLDS[1]):
    """
    Compute attendance percentage, risk status, exact recovery classes,
    and safe-skip buffer using integer math to avoid float rounding errors.
    """
    if conducted == 0:
        return {
            "percentage": None,
            "status": "NOT STARTED",
            "recovery_needed": 0,
            "safe_skips": 0,
            "advisory": "No lectures conducted yet.",
        }

    percentage = round((attended / conducted) * 100.0, 2)

    if 100 * attended < threshold_pct * conducted:
        status = "DEBARMENT RISK"
        deficit_num = threshold_pct * conducted - 100 * attended
        denom = 100 - threshold_pct
        recovery_needed = (deficit_num + denom - 1) // denom
        safe_skips = 0
        advisory = f"Attend next {recovery_needed} consecutive class(es) to reach {threshold_pct}%."
    else:
        recovery_needed = 0
        surplus_num = 100 * attended - threshold_pct * conducted
        safe_skips = surplus_num // threshold_pct
        if 100 * attended < (threshold_pct + warn_margin) * conducted:
            status = "WARNING"
            advisory = f"Borderline zone. Safe skip buffer: {safe_skips} class(es)."
        else:
            status = "SAFE"
            advisory = f"Compliant. Safe skip buffer: {safe_skips} class(es)."

    return {
        "percentage": percentage,
        "status": status,
        "recovery_needed": recovery_needed,
        "safe_skips": safe_skips,
        "advisory": advisory,
    }


def rank_subjects(records):
    """Attach computed metrics and sort subjects from highest to lowest risk."""
    enriched = []
    for rec in records:
        metrics = calculate_metrics(rec["attended"], rec["conducted"])
        enriched.append({**rec, **metrics})

    def sort_key(item):
        if item["percentage"] is None:
            return (1, 101.0, 0, item["code"])
        return (0, item["percentage"], -item["recovery_needed"], item["code"])

    return sorted(enriched, key=sort_key)


def compute_semester_summary(ranked_records):
    """Compute overall weighted semester statistics across all subjects."""
    total_attended = sum(r["attended"] for r in ranked_records)
    total_conducted = sum(r["conducted"] for r in ranked_records)
    overall_pct = round((total_attended / total_conducted) * 100.0, 2) if total_conducted > 0 else 0.0

    risk_count = sum(1 for r in ranked_records if r["status"] == "DEBARMENT RISK")
    warn_count = sum(1 for r in ranked_records if r["status"] == "WARNING")
    safe_count = sum(1 for r in ranked_records if r["status"] == "SAFE")
    total_recovery = sum(r["recovery_needed"] for r in ranked_records)

    return {
        "total_attended": total_attended,
        "total_conducted": total_conducted,
        "overall_pct": overall_pct,
        "risk_count": risk_count,
        "warn_count": warn_count,
        "safe_count": safe_count,
        "total_recovery": total_recovery,
    }


def read_non_negative_int(prompt):
    """Prompt repeatedly until the user supplies a valid non-negative integer."""
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
            if value < 0:
                print("  [!] Value cannot be negative. Try again.")
                continue
            return value
        except ValueError:
            print("  [!] Invalid input. Enter a whole number (e.g., 15).")


def add_subject(records, seen_codes):
    """Validate and insert a new course into the attendance list."""
    code = input("Enter Course Code (e.g., 2026CSAE100): ").strip().upper()
    if not code:
        print("  [!] Course code cannot be empty.")
        return
    if code in seen_codes:
        print(f"  [!] Course '{code}' already exists. Use Update instead.")
        return

    name = input("Enter Subject Name: ").strip()
    if not name:
        print("  [!] Subject name cannot be empty.")
        return

    conducted = read_non_negative_int("Total Classes Conducted: ")
    while True:
        attended = read_non_negative_int("Total Classes Attended : ")
        if attended > conducted:
            print(f"  [!] Attended ({attended}) cannot exceed Conducted ({conducted}).")
        else:
            break

    records.append({
        "code": code,
        "name": name,
        "attended": attended,
        "conducted": conducted,
    })
    seen_codes.add(code)
    save_records(records)
    print(f"  [OK] Added {code} ({name}) and saved to {CSV_FILE}.")


def log_attendance(records):
    """Update an existing subject via daily class logging or direct count edit."""
    if not records:
        print("  [!] No subjects found. Add a subject first.")
        return

    code = input("Enter Course Code to update: ").strip().upper()
    target = next((r for r in records if r["code"] == code), None)
    if target is None:
        print(f"  [!] Course '{code}' not found.")
        return

    print(f"  Current -> {target['code']} ({target['name']}): {target['attended']}/{target['conducted']}")
    print("  1. Mark Present (+1 Attended, +1 Conducted)")
    print("  2. Mark Absent  (+0 Attended, +1 Conducted)")
    print("  3. Overwrite Counts Manually")
    mode = input("  Choose update mode (1-3): ").strip()

    if mode == "1":
        target["attended"] += 1
        target["conducted"] += 1
    elif mode == "2":
        target["conducted"] += 1
    elif mode == "3":
        conducted = read_non_negative_int("  New Conducted Count: ")
        while True:
            attended = read_non_negative_int("  New Attended Count : ")
            if attended > conducted:
                print("  [!] Attended cannot exceed Conducted.")
            else:
                break
        target["attended"] = attended
        target["conducted"] = conducted
    else:
        print("  [!] Invalid mode selected.")
        return

    save_records(records)
    updated = calculate_metrics(target["attended"], target["conducted"])
    print(f"  [OK] Updated {code}: {target['attended']}/{target['conducted']} ({updated['status']}).")


def delete_subject(records, seen_codes):
    """Remove a course by course code and persist changes."""
    if not records:
        print("  [!] No subjects to delete.")
        return

    code = input("Enter Course Code to delete: ").strip().upper()
    for idx, rec in enumerate(records):
        if rec["code"] == code:
            removed = records.pop(idx)
            seen_codes.discard(code)
            save_records(records)
            print(f"  [OK] Deleted {removed['code']} ({removed['name']}).")
            return
    print(f"  [!] Course '{code}' not found.")


def format_report_text(records):
    """Build a printable ASCII table and semester risk summary string."""
    ranked = rank_subjects(records)
    summary = compute_semester_summary(ranked)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "=" * 94,
        "  SMART ATTENDANCE & SHORTAGE RISK PREDICTOR (SASRP) — ANALYTICS REPORT",
        f"  Generated: {timestamp}   |   Mandatory Threshold: {THRESHOLDS[0]}%",
        "=" * 94,
        f"{'Rank':<5} {'Code':<12} {'Subject':<24} {'Att/Cond':<10} {'Pct':<8} {'Status':<16} {'Action / Buffer'}",
        "-" * 94,
    ]

    for idx, item in enumerate(ranked, start=1):
        pct_str = f"{item['percentage']:6.2f}%" if item["percentage"] is not None else "   N/A "
        ratio = f"{item['attended']}/{item['conducted']}"
        if item["status"] == "DEBARMENT RISK":
            metric_note = f"+{item['recovery_needed']} class(es) needed"
        elif item["status"] in ("WARNING", "SAFE"):
            metric_note = f"Can skip {item['safe_skips']} class(es)"
        else:
            metric_note = "Not started"

        lines.append(
            f"{idx:<5} {item['code']:<12} {item['name'][:23]:<24} {ratio:<10} "
            f"{pct_str:<8} {item['status']:<16} {metric_note}"
        )

    lines.extend([
        "-" * 94,
        f"OVERALL WEIGHTED ATTENDANCE : {summary['total_attended']}/{summary['total_conducted']} "
        f"({summary['overall_pct']:.2f}%)",
        f"RISK BREAKDOWN              : {summary['risk_count']} Debarment Risk | "
        f"{summary['warn_count']} Warning | {summary['safe_count']} Safe",
        f"RECOVERY WORKLOAD           : {summary['total_recovery']} mandatory consecutive class(es) "
        "across at-risk courses",
        "=" * 94,
    ])
    return "\n".join(lines)


def export_text_report(records, filepath=REPORT_FILE):
    """Save formatted analytics summary to a plain-text report file."""
    if not records:
        print("  [!] No records available to export.")
        return
    report = format_report_text(records)
    try:
        with open(filepath, mode="w", encoding="utf-8") as handle:
            handle.write(report + "\n")
        print(f"  [OK] Report exported successfully to '{filepath}'.")
    except OSError as exc:
        print(f"  [ERROR] Could not export report: {exc}")


def main():
    """Main interactive CLI menu loop."""
    records, seen_codes = load_records()
    print(f"Loaded {len(records)} subject(s) from {CSV_FILE}.")

    while True:
        print("\n--- SASRP MAIN MENU (2026CSAE100) ---")
        print("1. Add New Subject")
        print("2. Log / Update Attendance")
        print("3. Delete Subject")
        print("4. View Ranked Risk Dashboard")
        print("5. Export Summary Report (.txt)")
        print("6. Save & Exit")

        choice = input("Select an option (1-6): ").strip()
        if choice == "1":
            add_subject(records, seen_codes)
        elif choice == "2":
            log_attendance(records)
        elif choice == "3":
            delete_subject(records, seen_codes)
        elif choice == "4":
            if not records:
                print("  [!] No subjects recorded yet.")
            else:
                print("\n" + format_report_text(records))
        elif choice == "5":
            export_text_report(records)
        elif choice == "6":
            save_records(records)
            print("All records saved. Exiting SASRP.")
            break
        else:
            print("  [!] Invalid selection. Choose a number between 1 and 6.")


if __name__ == "__main__":
    main()
```[span_1](start_span)[span_1](end_span)

---

### 2. `attendance_records.csv` (sample data file)

Isko same folder mein save kar lijiye taaki program run karte hi sample dashboard dikh jaaye[span_2](start_span)[span_2](end_span):

```csv
code,name,attended,conducted
2026CSAE100,Computational Thinking,17,20
2026CSAE101,Digital Design,17,22
2026MATH102,Calculus,13,20
ECE101,Basic Electronics,15,21
BU100,BMI-TREP Foundation,18,20