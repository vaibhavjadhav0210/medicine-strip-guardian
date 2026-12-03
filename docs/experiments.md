# Experiments Log

Use this file to record your experiments while testing real medicine strip photos (lighting, camera angle, shiny foil glare, Hindi vs English output, and Tesseract vs Gemini comparisons).

## Experiment 1: Baseline Unit & Pipeline Verification
- **Date:** Initial build
- **Setup:** Synthetic unit tests (`pytest`) with SQLite knowledge base of 45 common Indian medicines and 10 interaction rules.
- **Observation:** Safety checker successfully blocked unverified dose numbers (`5000 mg`) and reverted to exact database text.

## Experiment 2: 50 Real Strip Photos Evaluation (Pending User Photos)
- **How to run:**
  1. Place 50 strip photos in `tests/sample_images/`.
  2. Fill `tests/sample_images/labels.csv` with `filename,expected_name,expected_salt,expected_strength,expected_expiry`.
  3. Run `python -m tests.evaluate`.
  4. Results will be written automatically to `docs/metrics.md`.
