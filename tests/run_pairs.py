

import sys
import json
from pathlib import Path

# ---------------------------------------------------------
# Project root
# ---------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent

# Add project root to Python import path
sys.path.insert(0, str(ROOT))

from app.composer import compose


EXPANDED = ROOT / "expanded"


# ---------------------------------------------------------
# JSON loader
# ---------------------------------------------------------
def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------
# Find dataset file
# ---------------------------------------------------------
def find_file(folder, identifier):
    folder_path = EXPANDED / folder

    exact = folder_path / f"{identifier}.json"

    if exact.exists():
        return load_json(exact)

    matches = list(folder_path.glob(f"{identifier}*.json"))

    if not matches:
        raise FileNotFoundError(
            f"Could not find {identifier} in {folder_path}"
        )

    return load_json(matches[0])


# ---------------------------------------------------------
# Validate composer output
# ---------------------------------------------------------
def validate_action(action):

    required_fields = [
        "body",
        "cta",
        "send_as",
        "template_name",
        "template_params",
        "rationale",
    ]

    errors = []

    for field in required_fields:
        if field not in action:
            errors.append(f"missing field: {field}")

    body = str(action.get("body", ""))

    # Magicpin hard constraint:
    # URLs should not appear in message body.
    if "http://" in body.lower():
        errors.append("http URL found in body")

    if "https://" in body.lower():
        errors.append("https URL found in body")

    if "www." in body.lower():
        errors.append("www URL found in body")

    if not action.get("cta"):
        errors.append("empty CTA")

    if not action.get("send_as"):
        errors.append("empty send_as")

    if not action.get("rationale"):
        errors.append("empty rationale")

    return errors


# ---------------------------------------------------------
# Main test
# ---------------------------------------------------------
def main():

    pairs_file = EXPANDED / "test_pairs.json"

    data = load_json(pairs_file)
    pairs = data["pairs"]

    passed = 0
    failed = 0

    print("=" * 75)
    print("VERA — CANONICAL TEST PAIRS")
    print("=" * 75)
    print(f"Total tests: {len(pairs)}")
    print()

    for pair in pairs:

        test_id = pair["test_id"]
        trigger_id = pair["trigger_id"]
        merchant_id = pair["merchant_id"]
        customer_id = pair.get("customer_id")

        try:

            # Load trigger
            trigger = find_file(
                "triggers",
                trigger_id
            )

            # Load merchant
            merchant = find_file(
                "merchants",
                merchant_id
            )

            # Merchant tells us category
            category_slug = merchant["category_slug"]

            # Load category
            category = find_file(
                "categories",
                category_slug
            )

            # Load customer only when present
            customer = None

            if customer_id:
                customer = find_file(
                    "customers",
                    customer_id
                )

            # -------------------------------------------------
            # Call our deterministic composer
            # -------------------------------------------------
            action = compose(
                category,
                merchant,
                trigger,
                customer
            )

            # Validate output
            errors = validate_action(action)

            if errors:

                failed += 1

                print(
                    f"[FAIL] {test_id} | "
                    f"{trigger.get('kind')}"
                )

                for error in errors:
                    print(f"       -> {error}")

            else:

                passed += 1

                print(
                    f"[PASS] {test_id} | "
                    f"{trigger.get('kind')} | "
                    f"CTA={action.get('cta')}"
                )

        except Exception as e:

            failed += 1

            print(
                f"[ERROR] {test_id} | "
                f"{trigger_id}"
            )

            print(
                f"        {type(e).__name__}: {e}"
            )

    # ---------------------------------------------------------
    # Final result
    # ---------------------------------------------------------

    print()
    print("=" * 75)
    print("FINAL RESULT")
    print("=" * 75)

    print(f"PASSED : {passed}/{len(pairs)}")
    print(f"FAILED : {failed}/{len(pairs)}")

    print("=" * 75)

    if failed == 0:
        print("ALL CANONICAL TESTS PASSED BASIC VALIDATION.")
    else:
        print("SOME TESTS FAILED — WE NEED TO FIX THEM.")


if __name__ == "__main__":
    main()