set -e

if [ ! -d "./results" ]; then
  echo "results/ directory does not exist. Creating it now.."
  mkdir -p results
fi

if [[ ! -s transliteration/currier_normalized.tra ||
      ! -s transliteration/currier_normalized_no_digits.tra ||
      ! -s transliteration/currier_normalized_no_qmark.tra ||
      ! -s transliteration/currier_normalized_no_digit_qmark.tra ]]; then
    mkdir -p transliteration
    python3 data/preprocessing/download_currier.py \
        --revision bafb447bed0026a29b64d0064789b80edf6a18af \
        --overwrite
fi

for input in transliteration/currier_normalized*.tra; do
    name=$(basename "$input" .tra)

  if [ ! -f "results/${name}_unigram.txt" ]; then
    perl -I. langid_probdist.pl \
      -s -c "$input" \
      -p 'candidate_languages/train/*.tra' \
      -d unigram -v \
      > "results/${name}_unigram.txt"
  fi

  if [ ! -f "results/${name}_pattern.txt" ]; then
    perl -I. langid_probdist.pl \
      -s -c "$input" \
      -p 'candidate_languages/train/*.tra' \
      -d pattern -v \
      > "results/${name}_pattern.txt"
  fi

done