## ADDED Requirements

### Requirement: Candidate format, cost and source taken from the kit
The validator, the matcher, the bins, the score and the bootstrap SHALL take the candidate format and the cost rule from the kit's `kit.json`, and the hidden draw of a kit with its own `source.py` SHALL take the source, the packing and the plants from the kit's own modules. A `kit.json` without `candidate_format` or `cost`, as solar's, SHALL be the format `track` with cost `per_unit_mean`, and a kit without `source.py` SHALL use row 31's draw. The format `track` with cost `per_unit_mean` SHALL keep row 31's rules exactly (overlay first, score R − λ × C ÷ U with C the candidates left after the overlay, the private range of plants per planted unit); the format `train` with cost `per_candidate` SHALL use the radio kit's rules (score R − λ × C, with every candidate counted), and such a kit MAY publish its maximum of plants per unit in `kit.json`. The bootstrap SHALL compute each resample's score difference with the kit's cost rule. A kit naming an unknown format or cost rule SHALL be refused before any container is created.

#### Scenario: Two kits score the same counts by their own cost rules
- **GIVEN** a two-unit fixture, unit A with one recovery and two candidates and unit B with no recovery and two candidates, none on an overlay track, scored once under a kit with no `candidate_format` or `cost` field and once under a `train` kit, both with λ = 0.5
- **WHEN** `score.py` scores each and runs the bootstrap (10,000 resamples, seed 31) against a fixture champion with no recoveries and no candidates
- **THEN** the first score is 1 − 0.5 × 4 ÷ 2 = 0 and the `train` score is 1 − 0.5 × 4 = −1, and the lower bound of the interval is −1 under the first kit (resample B, B: 0 − 0.5 × 4 ÷ 2) and −2 under `train` (0 − 0.5 × 4)
- **AND** a kit naming the format `grid`, and one naming the cost rule `per_frame`, are each refused with reason `kit_invalid` and no container is created
