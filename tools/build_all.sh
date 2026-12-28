#!/bin/sh
# Rebuild a built book end to end, from the PDF-derived line boxes to the gated book.json.
#
#   sh tools/build_all.sh g07s1c              # from the committed line boxes
#   sh tools/build_all.sh g07s1c --from-pdf "Grade 7A ... .pdf"   # from the book itself
#
# The page ranges are per book and are part of the recipe: the content pages end where the
# answer models begin, and running the item reader past that point reads the answer tables as
# if they were exercises (it did, once, and the coverage gate caught it).
set -e
b="$1"
[ -n "$b" ] || { echo "usage: sh tools/build_all.sh <book>"; exit 2; }
case "$b" in
  g07s1c) AUDIO=g07s1; CONTENT_TO=122; KEY_FROM=123; KEY_TO=141; MODELS_FROM=107; MODELS_TO=141; EXAMS_FROM=142; EXAMS_TO=157 ;;
  g07s2c) AUDIO=g07s2; CONTENT_TO=50;  KEY_FROM=112; KEY_TO=119; MODELS_FROM=107; MODELS_TO=120; EXAMS_FROM=126; EXAMS_TO=141 ;;
  g08s1c) AUDIO=g08s1; CONTENT_TO=57;  KEY_FROM=111; KEY_TO=119; MODELS_FROM=107; MODELS_TO=141; EXAMS_FROM=95;  EXAMS_TO=145 ;;
  *) echo "unknown book $b: add its page ranges to tools/build_all.sh"; exit 2 ;;
esac
if [ "$2" = "--from-pdf" ]; then
  PDF="$3"
  [ -n "$PDF" ] || { echo "usage: sh tools/build_all.sh <book> --from-pdf <file.pdf>"; exit 2; }
  python3 tools/extract_text.py --book "$b" --pdf "$PDF"
  python3 tools/extract_boxes.py --book "$b" --pdf "$PDF"
fi
TB="--tables build/$b/tables.json"
[ -f "build/$b/tables.json" ] || TB=""
python3 tools/extract_items.py --book "$b" --to "$CONTENT_TO"
python3 tools/read_keys_g7a.py --book "$b" --from "$KEY_FROM" --to "$KEY_TO"
python3 tools/read_models_g7a.py --book "$b" --from "$MODELS_FROM" --to "$MODELS_TO"
python3 tools/read_exam_keys.py --book "$b" --from "$EXAMS_FROM" --to "$EXAMS_TO"
python3 tools/join_g7a.py --book "$b"
[ -f "build/$b/matching.json" ] && python3 tools/apply_matching.py --book "$b"
python3 tools/build_exams_g7a.py --book "$b" --out "build/$b/exams.json" --audio-dir "audio/$AUDIO"
python3 tools/build_book_g7a.py --book "$b" --out "build/$b/book.json" \
    --boxes "build/$b/boxes.json" --exams "build/$b/exams.json" $TB
python3 tools/gates.py --book "$b" --data "build/$b/book.json" --raw "build/$b/items.raw.json"
