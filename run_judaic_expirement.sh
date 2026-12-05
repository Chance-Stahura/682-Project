set -euo pipefail

if [[ ! -s judaic_languages/manifest.json || ! -s judaic_tests/manifest.json ]]; then
    echo "judaic_languages/ directory does not exist. Creating it now.."
    python3 data/preprocessing/download_judaic_languages.py \
    --revision 83e2954d964ca832dbd01a2b935c431214129038 \
    --seed 42 --overwrite
fi

if [ ! -d "./results" ]; then
  echo "results/ directory does not exist. Creating it now.."
  mkdir -p results
fi

perl -I. langid_probdist.pl \
-c 'judaic_tests/*.tes' -p 'judaic_languages/*.tra' \
-d unigram -v | tee results/judaic_regenerated_unigram.txt

perl -I. langid_probdist.pl \
-c 'judaic_tests/*.tes' -p 'judaic_languages/*.tra' \
-d pattern -v | tee results/judaic_regenerated_pattern.txt
