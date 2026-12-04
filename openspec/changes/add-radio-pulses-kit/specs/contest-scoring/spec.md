## ADDED Requirements

### Requirement: Candidate format, cost and source taken from the kit
The validator, the matcher, the bins, the score and the bootstrap SHALL take the candidate format and the cost rule from the kit's `kit.json`, and the hidden draw SHALL take the source, the packing and the plants from the kit's own modules. The format `track` with cost `per_unit_mean` SHALL keep row 31's rules exactly (score R − λ × C ÷ U); the format `train` with cost `per_candidate` SHALL use the radio kit's rules (score R − λ × C). The bootstrap SHALL compute each resample's score difference with the kit's cost rule. A kit naming an unknown format or cost rule SHALL be refused before any container is created.

#### Scenario: Two kits score the same counts by their own cost rules
- **GIVEN** a two-unit fixture with one recovery and four candidates in all, scored once under a `track` kit and once under a `train` kit, both with λ = 0.5
- **WHEN** `score.py` scores each and runs the bootstrap against a fixture champion with no recoveries and no candidates
- **THEN** the `track` score is 1 − 0.5 × 4 ÷ 2 = 0 and the `train` score is 1 − 0.5 × 4 = −1, and the full-sample bootstrap difference is 0 under `track` and −1 under `train`
- **AND** a kit naming the format `grid`, and one naming the cost rule `per_frame`, are each refused with reason `kit_invalid` and no container is created
