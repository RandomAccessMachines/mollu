#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/lean-env.sh
mkdir -p .check

lake build
lake env leanchecker -v Mollu
lake env lean tools/Audit.lean > .check/axioms.json
python3 tools/check_registry.py
python3 tools/check_registry.py --theorems > .check/theorems.txt
{
  printf 'import Mollu\nset_option pp.funBinderTypes true\n'
  while IFS= read -r theorem; do printf '#check %s\n' "$theorem"; done < .check/theorems.txt
} > .check/Statements.lean
lake env lean .check/Statements.lean > .check/theorem-statements.txt
diff -u research/theorem-statements.txt .check/theorem-statements.txt
lake env lean --run experiments/Reference.lean > .check/reference.json
python3 -m experiments.finite --lean .check/reference.json > .check/exact.json
lake env lean --run experiments/ReferenceBatch002.lean > .check/reference002.json
python3 -m experiments.foundations --lean .check/reference002.json --reference-only > .check/exact002.json
python3 -m experiments.projected_product > .check/projected-product.json
python3 -m experiments.precision_replay benchmarks/batch-002-refresh-m1-max.json > .check/precision-modes.json
lake env lean --run experiments/PrecisionReplay.lean .check/precision-modes.json > .check/precision-lean.json
python3 -m experiments.precision_replay benchmarks/batch-002-refresh-m1-max.json --lean .check/precision-lean.json > .check/precision-replay.json
diff -u benchmarks/batch-002-precision-replay.json .check/precision-replay.json
python3 -m experiments.rns_partitions benchmarks/batch-002-refresh-m1-max.json \
  --aux 4398047232001 4398044938241 > .check/rns-partitions.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json > .check/rns-joint.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json \
  --lean-input > .check/rns-choices.json
lake env lean --run experiments/RNSPlanningReplay.lean .check/rns-choices.json > .check/rns-replayed.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json \
  --check-replay .check/rns-replayed.json
lake env lean experiments/ReferenceBranchProjection.lean
python3 -m experiments.branch_projection > .check/branch-projection.json
diff -u benchmarks/batch-007-branch-projection.json .check/branch-projection.json
lake env lean experiments/ReferenceBranchRecovery.lean
python3 -m experiments.branch_recovery > .check/branch-recovery.json
diff -u benchmarks/batch-012-branch-recovery.json .check/branch-recovery.json
python3 -m experiments.cross_basis > .check/cross-basis.json
diff -u benchmarks/batch-010-cross-basis.json .check/cross-basis.json
python3 -m experiments.shared_decomposition > .check/shared-decomposition.json
python3 -m experiments.secret_basis > .check/secret-basis.json
diff -u benchmarks/batch-013-secret-basis.json .check/secret-basis.json
python3 -m experiments.prefix_campaign_analysis \
  benchmarks/batch-010-prefix35-confirmatory-m1-max.json \
  benchmarks/batch-010-prefix-ablation-m1-max.json > .check/paired-prefix-summary.json
diff -u benchmarks/batch-010-prefix-paired-summary.json .check/paired-prefix-summary.json
python3 -m experiments.key_transcript benchmarks/batch-011-asymmetric-refresh.json > .check/asymmetric-transcript.json
diff -u benchmarks/batch-011-key-transcript.json .check/asymmetric-transcript.json
python3 -m experiments.precision_replay --asymmetric benchmarks/batch-011-asymmetric-refresh.json \
  > .check/asymmetric-calibration.json
lake env lean --run experiments/PrecisionReplay.lean .check/asymmetric-calibration.json > .check/asymmetric-lean.json
python3 -m experiments.precision_replay --asymmetric benchmarks/batch-011-asymmetric-refresh.json \
  --lean .check/asymmetric-lean.json > .check/asymmetric-precision.json
diff -u benchmarks/batch-011-precision-replay.json .check/asymmetric-precision.json
python3 experiments/replay_batch014_review.py | diff - benchmarks/batch-014-evidence-replay.json
python3 experiments/replay_batch014_review.py --trace benchmarks/batch-014-trace-confirmation-m1-max.json \
  | diff - benchmarks/batch-014-trace-review-summary.json
python3 -m experiments.trace_planning --trace benchmarks/batch-014-trace-pilot-m1-max.json \
  | diff - benchmarks/batch-014-trace-planning.json
python3 -m experiments.shared_score --report benchmarks/batch-014-shared-score-m1-max.json \
  | diff - benchmarks/batch-014-shared-score-exact.json
python3 experiments/sparse_return_analysis.py benchmarks/batch-014-sparse-return-lazy-baseline.json \
  | diff - benchmarks/batch-014-sparse-return-lazy-summary.json
python3 -m experiments.trace_transcript | diff - benchmarks/batch-014-trace-transcript.json
lake env lean experiments/ReferenceSparseReturnLowering.lean
python3 experiments/replay_batch015_review.py --geometry \
  --layout benchmarks/batch-015-layout-pilot-m1-max.json \
  --diagnostic benchmarks/batch-015-pipeline-overlap-m1-max.json \
  --diagnostic benchmarks/batch-015-pipeline-build-overlap-m1-max.json \
  | diff - benchmarks/batch-015-pipeline-diagnostic-review.json
lake env lean experiments/ReferenceTraceSchedule.lean
python3 -m experiments.trace_schedule_oracle | diff - benchmarks/batch-016-trace-schedule-oracle.json
python3 experiments/replay_batch015_review.py \
  --schedule-oracle benchmarks/batch-016-trace-schedule-oracle.json \
  --small-mixed benchmarks/batch-016-mixed-seven-step-small-m1-max.json \
  | diff - benchmarks/batch-016-independent-receipts.json
for attempt in batch-016-frozen-confirmation batch-016-mixed-one-p-interference batch-016-mixed-one-p-retry-interference; do
  bundle="benchmarks/$attempt"
  gate=--ineligible-window
  if [[ "$attempt" == batch-016-frozen-confirmation ]]; then gate=--window; fi
  python3 experiments/replay_batch015_review.py \
    --campaign "$bundle/campaign.json" "$gate" "$bundle/observer.json" | diff - "$bundle/review.json"
done
lake env lean experiments/ReferenceNativeKeyPrefix.lean
python3 -m experiments.key_prefix_oracle | diff - benchmarks/batch-017-key-prefix-oracle.json
bundle=benchmarks/batch-017-capped-key-prefix
python3 -m experiments.key_prefix_oracle --deployment "$bundle/campaign.json" --window "$bundle/observer.json" \
  | diff - "$bundle/review.json"
python3 -m experiments.consumer_demand_oracle --lean-input > .check/b018-planner-input.json
lake env lean --run experiments/ReferenceConsumerDemand.lean .check/b018-planner-input.json > .check/b018-planner-replay.json
python3 -m experiments.consumer_demand_oracle --lean-output .check/b018-planner-replay.json \
  --access benchmarks/batch-018-native-consumer-access.json \
  | diff - benchmarks/batch-018-consumer-demand-oracle.json
python3 -m experiments.replay_consumer_access > .check/b018-consumer-access-replayed.json
lake env lean experiments/ReferenceConjugateInvariant.lean
python3 -m experiments.conjugate_invariant | diff - benchmarks/batch-019-conjugate-invariant.json
lake env lean experiments/ReferenceProjectiveRMSNorm.lean
python3 -m experiments.projective_rmsnorm --check benchmarks/batch-020-projective-rmsnorm-regression.json \
  > .check/b020-numerical-replay.json
lake env lean experiments/ReferenceCertifiedPrecision.lean
for variant in "" -linux-amd64; do
  manifest="benchmarks/batch-021-realized-profile${variant}.json"
  modes=".check/b021-cert-modes${variant}.json"
  selections=".check/b021-cert-lean${variant}.json"
  python3 -m experiments.certified_precision --manifest "$manifest" --lean-input > "$modes"
  lake env lean --run experiments/PrecisionReplay.lean "$modes" > "$selections"
  python3 -m experiments.certified_precision --manifest "$manifest" --lean "$selections" \
    | diff - "benchmarks/batch-021-realized-precision${variant}.json"
done
python3 -m experiments.evalmod_degree | diff - benchmarks/batch-024-evalmod-degree-comparison.json
python3 -m experiments.bgv_attention | diff - benchmarks/batch-025-integer-envelope.json
python3 -m experiments.parity_projection | diff - benchmarks/batch-026-parity-exact.json
python3 -m experiments.parity_cpu_compare | diff - benchmarks/batch-033-parity-comparison.json
python3 -m experiments.parity_prime_plan | diff - benchmarks/batch-034-parity-prime-plan.json
python3 -m experiments.parity_prime_plan --hybrid | diff - benchmarks/batch-035-parity-prime-plan.json
python3 -m experiments.signed_activation | diff - benchmarks/batch-036-signed-activation-exact.json
python3 -m experiments.batchboot_mask --exact | diff - benchmarks/batch-038-batchboot-windows.json
python3 -m experiments.batchboot_signed --exact | diff - benchmarks/batch-039-signed-halo-exact.json
python3 -m experiments.batchboot_signed --compare \
  benchmarks/batch-039-batchboot-signed-macos-arm64.json \
  benchmarks/batch-039-ckks-delta34-macos-arm64.json | diff - benchmarks/batch-039-signed-comparison.json
python3 -m experiments.centered_digits --verify benchmarks/batch-040-centered-digits-model.json
python3 -m experiments.joint_score_basis | diff - benchmarks/batch-041-joint-digits-basis.json
python3 -m experiments.coefficient_digits | diff - benchmarks/batch-043-coefficient-exact.json
python3 -m experiments.coefficient_precision | diff - benchmarks/batch-044-uniform-coefficient-precision.json
python3 -m experiments.traced_continuation | diff - benchmarks/batch-045-traced-continuation-exact.json
python3 -m experiments.two_stage_digits
python3 -m experiments.two_stage_joint_basis
python3 -m experiments.two_stage_holdout
python3 -m experiments.two_stage_compare \
  benchmarks/batch-046-matched-bank-m1max.json \
  benchmarks/batch-046-alternate-m1max.json \
  benchmarks/batch-046-joint-ci-ckks-206-split-rotation-m1max.json \
  benchmarks/batch-046-joint-ci-ckks-213-two-split-m1max.json \
  benchmarks/batch-046-fresh-holdout-m1max.json \
  | diff - benchmarks/batch-046-comparison.json
python3 -m experiments.two_stage_columns_fixture
python3 -m experiments.two_stage_forest_basis
python3 -m experiments.two_stage_column_bounds
python3 -m experiments.two_stage_column_compare benchmarks/batch-047-columns-fresh-m1max.json \
  | diff - benchmarks/batch-047-columns-comparison.json
python3 -m experiments.two_stage_column_compare benchmarks/batch-047-columns-prefix-followup-m1max.json \
  | diff - benchmarks/batch-047-columns-prefix-comparison.json
python3 -m experiments.two_stage_column_compare benchmarks/batch-047-columns-equal-footprint-m1max.json \
  | diff - benchmarks/batch-047-columns-equal-footprint-comparison.json
python3 -m experiments.two_stage_column_compare --uniform-window benchmarks/batch-047-columns-uniform-window-m1max.json
python3 -m experiments.two_stage_column_compare benchmarks/batch-048-half-ring-comparison-m1max.json \
  | diff - benchmarks/batch-048-half-ring-comparison.json
python3 -m experiments.two_stage_half_ring_wire | diff - benchmarks/batch-048-half-ring-transport-check.json
python3 -m experiments.two_stage_transport_compare | diff - benchmarks/batch-049-column-transport-comparison.json
python3 -m experiments.stories_ffn_compare | diff - benchmarks/batches-052-053-stories-ffn-comparison.json
python3 -m experiments.stories_ffn_degree_eight_compare | diff - benchmarks/batch-054-stories-ffn-degree-eight-comparison.json
python3 -m experiments.stories_ffn_matched_blocked_compare | diff - benchmarks/batch-056-stories-ffn-matched-blocked-comparison.json
python3 -m experiments.stories_ffn_bgv_replay | diff - benchmarks/batches-057-059-bgv-replay.json
python3 -m experiments.rebalanced_bgv_replay | diff - benchmarks/batch-063-rebalanced-quantizer-check.json
python3 -m experiments.stories_ffn_ci_replay --check-current-sources | diff - benchmarks/batch-061-stories-ffn-ci-comparison.json
python3 -m experiments.stories_ffn_output_quartic self-test
python3 -m experiments.adaptive_extension_replay --check-current-sources | diff - benchmarks/batch-065-adaptive-extension-replay.json
python3 -m experiments.stories_ffn_convolution_footprint self-test
python3 -m experiments.stories_ffn_affine_rank self-test
python3 -m experiments.stories_ffn_single_query_replay --check-current-sources | diff - benchmarks/batch-069-single-query-replay.json
lake env lean experiments/ReferenceStripedFFN.lean
python3 -m experiments.stories_ffn_inherited_replay --batch 070 --check-current-sources \
  | diff - benchmarks/batch-070-inherited-ffn-replay.json
python3 -m experiments.stories_ffn_inherited_replay --batch 072 --check-current-sources \
  | diff - benchmarks/batch-072-odd-stride-ffn-replay.json
for batch in 075 076; do
  python3 -m experiments.stories_first_layer_replay "$batch" --failure --check-current-sources \
    | diff - "benchmarks/batch-$batch-first-layer-replay.json"
done
python3 -m experiments.stories_first_layer_replay 081 --check-current-sources \
  | diff - benchmarks/batch-081-first-layer-replay.json
python3 -m experiments.stories_first_layer_basis_replay --failure --check-current-sources \
  | diff - benchmarks/batch-082-first-layer-replay.json
python3 -m experiments.stories_commuted_layer_replay --failure --check-current-sources \
  | diff - benchmarks/batch-083-commuted-layer-replay.json
python3 -c 'from experiments.stories_grade_orbit import check_small; check_small()'
python3 -m experiments.stories_layer_attribution_replay --check-current-sources \
  | diff - benchmarks/batch-085-layer-attribution-replay.json
python3 -c 'from experiments.stories_two_token_rank import packing_check; packing_check()'
python3 -m experiments.stories_activation_ladder_replay --check-current-sources \
  | diff - benchmarks/batch-087-activation-ladder-replay.json
python3 -m experiments.stories_restored_commuted_replay --failure --check-current-sources \
  | diff - benchmarks/batch-088-restored-commuted-replay.json
python3 -m experiments.stories_projected_commuted_replay --check-current-sources \
  --timing benchmarks/batch-092-projected-commuted-timing.json \
  --timing-process benchmarks/batch-092-projected-commuted-timing-process.json \
  | diff - benchmarks/batch-092-projected-commuted-replay.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 - <<'PY'
import json
from pathlib import Path

from experiments.stories_deferred_cache_norm import exact_fixture
from experiments.stories_two_token_lut import shared_mvb

b089 = json.loads(Path("benchmarks/batch-089-two-token-lut.json").read_bytes())
table = b089["selected_table"]
assert shared_mvb(table, b089["max_sum_abs_output_head_sensitivity"],
                  b089["B036_lwe_dimension"], b089["selected_ckks"]) == table["shared_mvb"]
b091 = json.loads(Path("benchmarks/batch-091-deferred-cache-normalization.json").read_bytes())
assert exact_fixture() == b091["exact_fixture"]
PY
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_mvb_mask_rank \
  --b089 benchmarks/batch-089-two-token-lut.json \
  --verify benchmarks/batch-093-mvb-mask-rank.json
python3 -m experiments.stories_masked_multivalue replay \
  | diff - benchmarks/batch-094-masked-multivalue-replay.json
python3 -m experiments.stories_factored_gap_control \
  --b089 benchmarks/batch-089-two-token-lut.json \
  --verify benchmarks/batch-095-factored-gap-control.json
python3 -m experiments.stories_torus_carry --b089 benchmarks/batch-089-two-token-lut.json \
  | diff - benchmarks/batch-096-torus-carry.json
python3 -m experiments.stories_interleaved_cubic \
  --b094 benchmarks/batch-094-masked-multivalue-fixture.json \
  --verify benchmarks/batch-097-interleaved-cubic-fixture.json
python3 -m experiments.replay_stories_cubic \
  | diff - benchmarks/batch-097-interleaved-cubic-replay.json
python3 -m experiments.stories_cubic_address_envelope \
  | diff - benchmarks/batch-098-cubic-address-envelope.json
python3 -m experiments.stories_cubic_joint_noise \
  --verify benchmarks/batch-099-cubic-joint-noise.json
python3 -m experiments.stories_cubic_fresh_masks \
  --verify benchmarks/batch-100-cubic-fresh-masks.json
python3 -m experiments.stories_categorical_rounding \
  --verify benchmarks/batch-101-categorical-rounding.json
python3 -m experiments.stories_categorical_cubic replay \
  | diff - benchmarks/batch-102-categorical-cubic-replay.json
python3 -m experiments.stories_paid_return_screen \
  --verify benchmarks/batch-103-paid-return-screen.json
python3 -m experiments.stories_cubic_security_screen \
  --verify benchmarks/batch-104-cubic-security-screen.json
python3 -m experiments.stories_odd_gap_gate \
  --verify benchmarks/batch-105-packed-odd-gap-replay.json
python3 -m experiments.stories_raised_cubic \
  | diff - benchmarks/batch-106-raised-cubic-replay.json
python3 -m experiments.stories_modular_attention \
  --verify benchmarks/batch-107-modular-attention-width.json
python3 -m experiments.stories_torus_residue_bridge --require-transport \
  | diff - benchmarks/batch-108-torus-residue-bridge-replay.json
python3 -m experiments.stories_modular_value replay \
  --verify benchmarks/batch-109-modular-value-replay.json
python3 -m experiments.stories_packed_attention \
  --verify benchmarks/batch-110-packed-attention-replay.json
python3 -m experiments.stories_guarded_lift --verify
python3 -m experiments.stories_digit_lookup \
  | diff - benchmarks/batch-111-digit-lookup-replay.json
python3 -m experiments.stories_digit_product --batch 112 \
  | diff - benchmarks/batch-112-digit-product-replay.json
python3 -m experiments.stories_coordinate_product \
  --verify benchmarks/batch-113-coordinate-product-replay.json
python3 -m experiments.stories_digit_product --batch 114 \
  | diff - benchmarks/batch-114-asymmetric-digit-product-replay.json
python3 -m experiments.stories_paired_horner \
  | diff - benchmarks/batch-115-paired-horner-replay.json
python3 -m experiments.stories_prepared_cubic \
  | diff - benchmarks/batch-116-prepared-cubic-replay.json
python3 -m experiments.stories_noisy_gap_projection \
  | diff - benchmarks/batch-116-noisy-gap-projection.json
python3 -m experiments.stories_guarded_cubic \
  | diff - benchmarks/batch-117-guarded-cubic-replay.json
python3 -m experiments.stories_server_gap 118 \
  | diff - benchmarks/batch-118-server-gap-replay.json
python3 -m experiments.stories_server_gap 119 \
  | diff - benchmarks/batch-119-gap-row-isolation-replay.json
python3 -m experiments.stories_server_gap 120 \
  | diff - benchmarks/batch-120-trace-noise-replay.json
python3 -m experiments.stories_strided_value \
  | diff - benchmarks/batch-122-strided-value.json
python3 -m experiments.stories_field_bridge 123 \
  | diff - benchmarks/batch-123-small-field-products-replay.json
python3 -m experiments.stories_field_bridge 124 \
  | diff - benchmarks/batch-124-bundled-fields-replay.json
python3 -m experiments.stories_field_bridge 126 \
  | diff - benchmarks/batch-126-field-operators-replay.json
python3 -m experiments.stories_field_bridge 127 --require-arm separate \
  | diff - benchmarks/batch-127-prepared-field-value-replay.json
python3 -m experiments.stories_field_bridge 128 --require-arm separate \
  | diff - benchmarks/batch-128-deep-field-value-replay.json
python3 -m experiments.stories_field_bridge 128 --require-arm bundle \
  | diff - benchmarks/batch-128-deep-field-value-replay.json
python3 -m experiments.stories_rounded_weights \
  | diff - benchmarks/batch-129-rounded-value-weights.json
python3 -m experiments.stories_rounded_weights \
  --check-witness benchmarks/batch-129-held-out-witness.json
python3 -m experiments.stories_quantized_full_value --require-arm separate \
  | diff - benchmarks/batch-130-quantized-full-value-replay.json
python3 -m experiments.stories_lane_projected_value --require-arm both \
  | diff - benchmarks/batch-131-lane-projected-value-replay.json
python3 -m experiments.stories_terminal_packed_attention replay --require-pass \
  --fixture benchmarks/batch-132-terminal-packed-attention-fixture.json \
  --raw benchmarks/batch-132-terminal-packed-attention-raw.json \
  | diff - benchmarks/batch-132-terminal-packed-attention-replay.json
python3 -m experiments.stories_four_lane_screen \
  | diff - benchmarks/batch-133-four-lane-screen.json
python3 -m experiments.stories_integer_gate_width --verify benchmarks/batch-134-integer-gate-width.json
lake env lean experiments/ReferenceFeaturePanels.lean
lake env lean experiments/ReferenceNibbleSelection.lean
python3 -m experiments.stories_nibble_table_fold --verify benchmarks/batch-136-nibble-table-fold-exact.json
python3 -m experiments.replay_packed_gate_cycle \
  | diff - benchmarks/batches-135-137-packed-gate-replay.json
python3 -m experiments.stories_bin_local_grid --verify benchmarks/batch-138-bin-local-grid.json
python3 -m experiments.replay_bin_local_native \
  | diff - benchmarks/batches-139-143-bin-local-native-replay.json
python3 -m experiments.stories_bin_local_affine_grid --verify
python3 -m experiments.replay_bin_local_affine --summary > .check/batch-145-bin-local-affine-replay.json
diff -u benchmarks/batch-145-bin-local-affine-replay.json .check/batch-145-bin-local-affine-replay.json
python3 -m experiments.stories_raw_selector_depth > .check/batch-146-raw-selector-obstruction.json
diff -u benchmarks/batch-146-raw-selector-obstruction.json .check/batch-146-raw-selector-obstruction.json
python3 -m experiments.stories_bin_local_round_free_grid --verify
python3 -m experiments.replay_character_layout > .check/batches-148-150-character-layout-replay.json
diff -u benchmarks/batches-148-150-character-layout-replay.json .check/batches-148-150-character-layout-replay.json
python3 -m experiments.stories_round_free_character_grid --verify
python3 -m experiments.stories_round_free_f30_grid --verify
python3 -m experiments.replay_character_layout --round-free > .check/batch-153-round-free-character-replay.json
diff -u benchmarks/batch-153-round-free-character-replay.json .check/batch-153-round-free-character-replay.json
python3 -m experiments.replay_projection_ingress > .check/batches-154-157-projection-ingress-replay.json
diff -u benchmarks/batches-154-157-projection-ingress-replay.json .check/batches-154-157-projection-ingress-replay.json
python3 -m experiments.stories_direct_gain_envelope --verify
python3 -m experiments.stories_small_gain_envelope --verify
python3 -m experiments.replay_aligned_gain > .check/batches-158-163-aligned-gain-replay.json
diff -u benchmarks/batches-158-163-aligned-gain-replay.json .check/batches-158-163-aligned-gain-replay.json
python3 -m experiments.stories_rank_plateau --verify benchmarks/batch-164-rank-plateau.json
python3 -m experiments.projected_return_oracle
python3 -m experiments.replay_projected_slot_transport > .check/batches-165-166-slot-transport-replay.json
diff -u benchmarks/batches-165-166-slot-transport-replay.json .check/batches-165-166-slot-transport-replay.json
python3 -m experiments.p47_value_split > .check/batch-167-p47-value-split-exact.json
diff -u benchmarks/batch-167-p47-value-split-exact.json .check/batch-167-p47-value-split-exact.json
python3 -m experiments.replay_weighted_projection > .check/batch-167-weighted-projection-replay.json
diff -u benchmarks/batch-167-weighted-projection-replay.json .check/batch-167-weighted-projection-replay.json
python3 -m experiments.replay_shared_weighted_projection > .check/batch-168-shared-weighted-replay.json
diff -u benchmarks/batch-168-shared-weighted-replay.json .check/batch-168-shared-weighted-replay.json
python3 -m experiments.stories_raw_bgv_gain --verify
python3 -m experiments.replay_attention_successor > .check/batch-170-projected-residual-rms-replay.json
diff -u benchmarks/batch-170-projected-residual-rms-replay.json .check/batch-170-projected-residual-rms-replay.json
python3 -m experiments.replay_shared_rms > .check/batch-171-shared-rms-replay.json
diff -u benchmarks/batch-171-shared-rms-replay.json .check/batch-171-shared-rms-replay.json
python3 -m experiments.replay_rms_refresh_continuation | diff - benchmarks/batch-172-rms-refresh-replay.json
python3 -m experiments.stories_guarded_coordinates --verify
python3 -m experiments.replay_pair_layer | diff - benchmarks/batch-174-paired-first-layer-replay.json
python3 -m experiments.replay_rms_retag_screen | diff - benchmarks/batch-175-rms-retag-replay.json
python3 -m experiments.replay_dot_rounding | diff - benchmarks/batch-176-dot-rounding-replay.json
python3 -m experiments.replay_delayed_pair_layer | diff - benchmarks/batch-177-delayed-first-layer-replay.json
python3 -m experiments.replay_module_sign | diff - benchmarks/batch-178-module-sign-replay.json
python3 -m experiments.stories_sign_alias --verify | diff - benchmarks/batch-178-sign-alias.json
python3 -m experiments.replay_early_dot_scale | diff - benchmarks/batch-179-early-dot-scale-replay.json
python3 -m experiments.compact_periodic_gain_screen | diff - benchmarks/batch-180-compact-periodic-screen.json
python3 -m experiments.replay_prune_session_trace > .check/batch-182-prune-trace.json
python3 -m experiments.replay_b183_holdout | diff - benchmarks/batch-183-first-block-holdout-replay.json
python3 -m experiments.periodic_state_screen | diff - benchmarks/batch-184-periodic-state-screen.json
python3 -m experiments.late_periodic_return | diff - benchmarks/batch-185-late-periodic-return-screen.json
python3 -m experiments.prime_character_return | diff - benchmarks/batch-186-prime-character-return.json
python3 -m experiments.address_carry_screen | diff - benchmarks/batch-187-address-carry-screen.json
python3 -m experiments.protected_quotient_screen | diff - benchmarks/batch-188-protected-quotient.json
python3 -m experiments.replay_b189_mixed_fold | diff - benchmarks/batch-189-mixed-fold-replay.json
python3 -m experiments.affine_torus_address | diff - benchmarks/batch-190-affine-torus-address.json
python3 -m experiments.wide_field_bit | diff - benchmarks/batch-191-wide-field-bit-replay.json
python3 -m experiments.smooth_affine_gain_screen | diff - benchmarks/batch-192-smooth-affine-gain.json
python3 -m experiments.stories_b193_weighted_depth_five --verify benchmarks/batch-193-weighted-depth-five.json > .check/batch-193-depth-five-verified.json
python3 -m experiments.projective_pade_attention | diff - benchmarks/batch-194-projective-pade-attention.json
python3 -m experiments.block_dither_screen | diff - benchmarks/batch-195-block-dither.json
python3 -m experiments.shared_stochastic_mask | diff - benchmarks/batch-196-shared-stochastic-mask.json
python3 -B experiments/shared_mask_cohort_screen.py --verify
python3 -m experiments.saturated_cubic_gain | diff - benchmarks/batch-198-saturated-cubic-gain.json
python3 -m experiments.low_code_rotation | diff - benchmarks/batch-199-low-code-rotation-replay.json
python3 -m experiments.high_code_return | diff - benchmarks/batch-200-high-code-return-replay.json
python3 -m experiments.taylor_weighted_return_screen --verify
python3 -m experiments.replay_b202_witness
python3 -m experiments.replay_b203_consumer_rms | diff - benchmarks/batch-203-consumer-rms-replay.json
python3 -m experiments.aligned_odd_carrier_screen --verify
python3 -m experiments.broadcast_inverse_screen | diff - benchmarks/batch-205-broadcast-inverse.json
python3 -m experiments.observe_b206_consumer_rms audit \
  benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02 --verify-summary
python3 -m experiments.replay_b207_scalar_factor
python3 -m experiments.canonical_odd_rgsw_screen --verify
python3 -m experiments.replay_b209_scalar_metadata | diff - benchmarks/batch-209-scalar-metadata-replay.json
python3 -m experiments.replay_b210_isolated_first_block benchmarks/batch-210-isolated-qualification/qualification.json \
  | diff - benchmarks/batch-210-isolated-qualification/replay.json
python3 -m experiments.observe_b210_isolated_first_block audit \
  benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6 --verify-summary \
  > .check/batch-210-isolated-timing.json
python3 -m experiments.factored_noise_maps_screen --verify
python3 -m experiments.shared_projective_attention --verify
python3 -m experiments.delayed_coefficient_fold --verify
python3 -m experiments.replay_b215_common_rms_square | diff - benchmarks/batch-215-common-rms-square-replay.json
python3 -m experiments.query_crt_head_fold --verify
python3 experiments/independent_query_crt_witness.py > .check/batch-216-independent.json
python3 -m experiments.small_field_occupancy --verify
python3 -m experiments.shared_field_readouts --verify
python3 experiments/independent_sparse_alignment.py
python3 -m experiments.replay_b219_small_field_receiver | diff - benchmarks/batch-219-small-field-receiver-replay.json
python3 -m experiments.replay_protected_carrier --verify
python3 -m experiments.b221_split_residual_preflight | diff - benchmarks/batch-221-split-residual-preflight.json
python3 -m experiments.replay_b221_split_residual | diff - benchmarks/batch-221-split-residual-replay.json
python3 -m experiments.carrier_carry --verify
python3 -m experiments.replay_b223_protected_remainder --verify
python3 -m experiments.signed_carry_lookup --verify
python3 -m experiments.early_carry_replay
python3 -m experiments.scaled_carry_replay
python3 -m experiments.replay_b227_direct_carry --verify
python3 -m experiments.replay_b228_fused_projection --verify
python3 -m experiments.packed_selector_lanes --verify
python3 -m experiments.block_selector_fusion --verify
python3 -m experiments.retained_pitch_donor --verify
python3 -m experiments.replay_b232_holdout_witnesses
python3 -m experiments.replay_b233_block_rotor --verify
python3 -m experiments.replay_b234_weighted_block_donor --verify
if [[ -n "${MOLLU_BATCHBOOT_ARCHIVE:-}" ]]; then
  python3 -m experiments.sparse_batch_ingress --batchboot "$MOLLU_BATCHBOOT_ARCHIVE" --verify
else
  printf '%s\n' 'B235 external BatchBoot archive replay skipped. Set MOLLU_BATCHBOOT_ARCHIVE to the pinned archive.'
fi
python3 -m experiments.replay_b236_packed_reply > .check/batch-236-replay.json
python3 -m experiments.replay_b237_bgv_packed_phase --verify
python3 -m experiments.replay_b238_ci_quarter_reply --verify
python3 -m experiments.replay_b239_classifier_transaction \
  benchmarks/batch-239-classifier-transaction/3b082775-f4e2-460a-8aab-8d1dc082ae7e --verify-summary
python3 -m experiments.replay_b240_bgv_early_drop --verify --require-admission
python3 -m experiments.replay_b239_classifier_transaction \
  benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d --verify-summary
python3 -m experiments.replay_b242_fresh_client --verify --require-pass
python3 -m experiments.replay_b239_classifier_transaction \
  benchmarks/batch-243-fresh-client-transaction/2382cff9-7462-4a77-a6bc-368fbcfae2d2 --verify-summary
python3 -m experiments.replay_b244_std_lean_chain --verify
python3 -m experiments.stories_b245_parity_reply --verify
python3 -m experiments.replay_b246_stories_parity_reply --verify
python3 -m experiments.replay_b247_direct_prepared_ckks --verify --require-admission
python3 -m experiments.stories_b248_quadratic_prepared --verify
python3 -m experiments.replay_b249_ckks_rms_energy --verify --require-admission
python3 -m experiments.stories_b250_split_rms_energy --verify
python3 -m experiments.review_b250_early_low
python3 -m experiments.replay_b251_cold_reply_plan --verify
python3 -m experiments.feature_fold_frontier --verify
python3 -m experiments.replay_b253_cold_first_transaction \
  --pilot benchmarks/batch-253-cold-first-transaction-pilot-raw.json --verify-summary
python3 -m experiments.replay_b253_cold_first_transaction \
  benchmarks/batch-253-cold-first-transaction/572af1a9-9d83-463d-b77b-6119fb9f64bf --verify-summary --require-eligible
python3 -m experiments.replay_b256_outer_rlwe_cold \
  --pilot benchmarks/batch-256-outer-rlwe-cold-pilot-raw.json --verify-summary
python3 -m experiments.replay_b256_outer_rlwe_cold \
  benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8 --verify-summary --require-eligible
python3 -m experiments.replay_b254_native_four_key_fold --verify
python3 -m experiments.replay_b255_sparse_outer_rlwe --verify
python3 -m experiments.stories_b257_unit_drop_scale --verify
python3 -m experiments.review_b257_unit_drop_scale
python3 -m experiments.stories_b258_late_bgv_square --verify
python3 -m experiments.stories_b259_high_fold_drop --verify
python3 -m experiments.review_b259_masked_drop
python3 -m experiments.stories_b260_coefficient_projection --verify
python3 -m experiments.projected_square_obstruction
python3 -m experiments.stories_b262_rounded_masks --verify
python3 -m experiments.replay_b263_paired_head \
  --raw benchmarks/batch-263-paired-head-raw.json \
  --control benchmarks/batch-263-paired-head-b254-control.json \
  | diff - benchmarks/batch-263-paired-head-replay.json
python3 -m experiments.replay_b264_paired_chunk benchmarks/batch-264-paired-chunk-raw.json \
  | diff - benchmarks/batch-264-paired-chunk-replay.json
python3 -m experiments.replay_b265_paired_transport --pilot benchmarks/batch-265-paired-transport-pilot.json \
  | diff - benchmarks/batch-265-paired-transport-pilot-replay.json
b265_campaign=benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14
python3 -m experiments.replay_b265_paired_transport "$b265_campaign" --require-eligible \
  | diff - "$b265_campaign/summary.json"
python3 -m experiments.stories_b266_bgv_row_pair --verify
python3 -m experiments.stories_b219_small_field_receiver --fixture > .check/b266-prepared.json
python3 -m experiments.review_b266_row_pair .check/b266-prepared.json benchmarks/batch-170-residual-rms-fixture.json \
  | diff - benchmarks/batch-266-bgv-row-pair-independent.json
python3 -m experiments.preflight_b267_rms_ingress "$b265_campaign/campaign.json" "$b265_campaign/summary.json" \
  benchmarks/batch-170-residual-rms-fixture.json | diff - benchmarks/batch-267-rms-ingress-preflight.json
python3 -m experiments.review_b267_sine_counterexample benchmarks/batch-170-residual-rms-fixture.json \
  | diff - benchmarks/batch-267-sine-counterexample.json
python3 -m experiments.replay_b268_refresh_screen > .check/b268-stock-refresh-screen.json
python3 -m experiments.replay_b268_live_normalization --verify
python3 -m experiments.review_b268_live_cts benchmarks/batch-268-live-attribution-raw.json \
  > .check/b268-independent-cts.json
python3 -m experiments.stories_b269_periodic_rms --verify
python3 -m experiments.replay_b270_low_diagonal | diff - benchmarks/batch-270-low-diagonal-rms-replay.json
python3 -m experiments.replay_b271_paid_scale | diff - benchmarks/batch-271-paid-scale-rms-replay.json
python3 -m experiments.stories_b272_fused_inverse --verify
python3 -m experiments.replay_b272_independent . > .check/b272-independent.txt
python3 -m experiments.replay_b274_sparse_raised_phase | diff - benchmarks/batch-274-sparse-raised-phase-replay.json
python3 -m experiments.review_b274_sparse_phase benchmarks/batch-274-sparse-raised-phase-raw.json > .check/b274-independent.json
python3 -m experiments.replay_b275_rms_reference --verify
python3 -m experiments.replay_b275_independent
python3 -m experiments.replay_b276_sparse_bridge | diff - benchmarks/batch-276-sparse-bridge-replay.json
python3 -m experiments.replay_b277_compact_scalar > .check/b277-compact-scalar.json
python3 experiments/stories_b278_short_scale.py --check benchmarks/batch-278-short-scale.json
python3 -m experiments.replay_b279_reduced_energy | diff - benchmarks/batch-279-reduced-energy-replay.json
python3 -m experiments.coefficient_address_rms --verify > .check/b280-coefficient-address.json
python3 -m experiments.replay_b281_wide_energy | diff - benchmarks/batch-281-wide-energy-replay.json
python3 -m experiments.replay_b282_fresh_scalar --verify
python3 experiments/stories_b283_scale_budget.py --verify
python3 experiments/stories_b284_prime_scout.py --verify
python3 -m experiments.replay_b285_scalar_trace
python3 -m experiments.stories_b286_cosine_rounding --verify > .check/b286-cosine-rounding.json
python3 experiments/stories_b287_upper_giant.py --verify
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 experiments/stories_b288_even_giant.py --verify > .check/b288-even-giant.json
python3 experiments/replay_b289_factor_product.py --verify
python3 -m experiments.stories_b290_factor_attribution --verify
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 experiments/stories_b291_compact_factor.py --verify > .check/b291-compact-factor.json
python3 -m experiments.stories_b292_repeated_drop --verify
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 experiments/stories_b293_error_feedback.py --verify
python3 experiments/replay_b293_auxiliary_lowering.py
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 experiments/stories_b294_fixed_denominator.py --verify
python3 -m experiments.stories_b295_power_collision --verify
python3 -m experiments.stories_b296_preangle_bypass --verify
python3 -m experiments.stories_b297_cubic_dual
python3 -m experiments.stories_b298_postfold_bypass --verify
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 experiments/stories_b299_first_power_width.py --verify
python3 -m experiments.stories_b300_offset_capacity --verify
python3 -m experiments.stories_b301_full_occupancy_bgv --verify
python3 -m experiments.replay_b302_dense_native --verify
python3 -m experiments.replay_b303_ci_scale --verify
python3 -m experiments.replay_b304_dense_fresh_client benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9 --verify-summary
python3 -m experiments.replay_b305_ci_recenter --verify
lake env lean experiments/ReferenceCIDenseHeadroom.lean
python3 -m experiments.replay_b304_dense_fresh_client benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d --require-eligible --verify-summary
python3 -m experiments.stories_b307_score_contrast_scout | cmp - benchmarks/batch-307-score-contrast-scout.json
python3 -m experiments.replay_b307_native_contrast --verify
python3 -m experiments.stories_b308_retained_contrast --b307 benchmarks/batch-307-masked-score-square-raw.json --verify
python3 -m experiments.replay_b309_retained_bgv --verify
python3 -m experiments.replay_b310_retuned_ci --verify
python3 -m experiments.replay_b311_ci_square_rescale --verify
lake env lean experiments/ReferenceCISquareHeadroom.lean
python3 -m experiments.stories_b312_ci_precision_headroom --verify
python3 -m experiments.replay_b312_native_h47 --verify
python3 -m experiments.replay_b313_live_square benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8 --require-eligible --verify-summary
python3 -m experiments.stories_b314_security_fairness --verify
python3 -m experiments.replay_b315_bgv_ring_lift --verify
python3 -m experiments.replay_b316_bgv_sized_keep --verify
python3 -m experiments.stories_b317_ci_preserved_scales --verify
python3 -m experiments.stories_b318_ci_sized_square_prime --verify
python3 -m experiments.replay_b319_ci_n8192 --verify
python3 -m experiments.stories_b320_bgv_even_chart --verify
python3 -m experiments.replay_b321_bgv_native_sparse --verify
python3 -m experiments.replay_b322_n8192_live_square benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934 --require-eligible --verify-summary
python3 -m experiments.stories_b323_anchored_energy --verify
python3 -m experiments.replay_b323_rms_scalar --verify
lake env lean experiments/ReferenceStoriesRmsScalar.lean
python3 -m experiments.stories_b324_dual_precision --verify
python3 -m experiments.stories_b324_dual_quantizer_price --verify
python3 -m experiments.review_b324_energy_bands --verify --precision-receipt benchmarks/batch-324-dual-precision.json
python3 -m experiments.review_b324_cross_energy --verify
lake env lean experiments/ReferenceSplitDotCapacity.lean
python3 -m experiments.stories_b325_refined_heads --verify
python3 -m experiments.review_b325_refined_heads
python3 -m experiments.stories_b326_cross_energy_phase --verify
python3 -m experiments.review_b326_phase --verify
python3 -m experiments.stories_b327_shared_difference --verify
python3 -m experiments.review_b327_shared_f13
python3 -m experiments.stories_b328_owner_aligned_factor --verify
python3 -m experiments.review_b328_owner_phase
python3 -m experiments.stories_b329_release_anchor --verify
python3 -m experiments.review_b329_release_anchor
python3 -m experiments.replay_b330_native_tensor
python3 -m experiments.stories_b331_row_local_heads --verify
python3 -m experiments.stories_b332_inter_tensor_drop --verify
python3 -m experiments.review_b332_inter_tensor_drop
python3 -m experiments.stories_b333_value_gram_reuse --verify
python3 -m experiments.stories_b334_final_projection --verify
lake env lean experiments/ReferenceFeatureFoldConstant.lean
python3 -m experiments.b335_lwe_screen --verify
if [[ -n "${MOLLU_OPTDIGITS_ARCHIVE:-}" ]]; then
  python3 -m experiments.stories_b336_score_calibration --archive "$MOLLU_OPTDIGITS_ARCHIVE" --verify
  python3 -m experiments.review_b336_calibration "$MOLLU_OPTDIGITS_ARCHIVE" \
    --receipt benchmarks/batch-336-live-score-calibration.json
  python3 -m experiments.stories_b341_hidden_cross_classifier --archive "$MOLLU_OPTDIGITS_ARCHIVE" --verify
  python3 -m experiments.review_b341_hidden_cross "$MOLLU_OPTDIGITS_ARCHIVE"
else
  printf '%s\n' 'B336/B341 Optdigits replays skipped. Set MOLLU_OPTDIGITS_ARCHIVE to the pinned archive.'
fi
python3 -m experiments.replay_b337_prune_key_cache --verify
python3 -m experiments.replay_b338_prune_key_slabs --verify
python3 -m experiments.replay_b339_prune_batch_slabs --verify
python3 -m experiments.review_b339_batch_intervals
python3 -m experiments.replay_b340_prune_cross_prefix --verify
python3 -m experiments.review_b340_prefix_slabs
lake env lean experiments/ReferenceSlabGather.lean
python3 -m experiments.replay_b343_prune_dispatch --verify
python3 -m experiments.review_b343_descriptor_intervals
python3 -m experiments.replay_b344_prune_reserved_batch --verify
python3 -m experiments.review_b344_reserved_batches
python3 -m experiments.replay_b346_cpu_switch_chain benchmarks/batch-346-cpu-switch-chain > .check/b346-summary.json
diff -u benchmarks/batch-346-cpu-switch-chain/summary.json .check/b346-summary.json
lake env lean experiments/ReferenceFoldSupport.lean
lake env lean experiments/ReferenceCoefficientHeadFold.lean
lake env lean experiments/ReferenceQuotientDestination.lean
lake env lean experiments/ReferenceKeyGraphSecurity.lean
python3 -m experiments.lattice_security_audit --check
python3 -m unittest discover -s experiments -v
(cd experiments/ckks && GOMAXPROCS=2 go test -count=1 ./...)
(cd experiments/quantized && GOMAXPROCS=2 go test -count=1 ./...)
