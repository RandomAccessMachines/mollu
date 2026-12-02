"""Regressions for exact coefficient/profile binding and precision admission."""

from dataclasses import replace
from fractions import Fraction
import unittest

from experiments import certified_precision as precision
from experiments.execution_provenance import digest_json, strict_json


class PrecisionProfileTests(unittest.TestCase):
    def test_realized_scale_and_message_ratio(self):
        document, _ = precision.load_manifest()
        body = document["body"]
        self.assertEqual(body["evalmod"]["log_message_ratio"], 8)
        self.assertEqual(Fraction(body["scale_down_scale"]), 1 << 47)
        self.assertEqual(Fraction(body["input_scale"]), 1 << 40)
        rho, *_ = precision.check_profile(body)
        self.assertGreater(rho, Fraction(1, 257))
        self.assertLess(rho, Fraction(1, 255))

    def test_reject_altered_coefficient_even_with_new_digest(self):
        document = strict_json(precision.MANIFEST_PATH.read_bytes())
        coefficients = document["body"]["evalmod"]["coefficients_real"]
        coefficients[0] = str(Fraction(coefficients[0]) + Fraction(1, 100))
        with self.assertRaisesRegex(ValueError, "content hash mismatch"):
            precision.profile_digest(document, precision.PROFILE_DIGEST)
        document["body_sha256"] = digest_json(document["body"])
        with self.assertRaisesRegex(ValueError, "stale or unreviewed"):
            precision.profile_digest(document, precision.PROFILE_DIGEST)

    def test_reject_stale_manifest_source(self):
        document = strict_json(precision.MANIFEST_PATH.read_bytes())
        document["source_files_sha256"]["go.mod"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "stale precision profile source go.mod"):
            precision.check_profile_sources(document)

    def test_reviewed_receipt_does_not_allow_digest_override(self):
        for path in precision.PINNED_PROFILE_DIGESTS:
            with self.subTest(profile=path.name):
                with self.assertRaisesRegex(ValueError, "requires its pinned digest"):
                    precision.load_manifest(path, "0" * 64)

    def test_pinned_profiles_differ_in_scalar_evaluation_material(self):
        primary, _ = precision.load_manifest()
        alternate, _ = precision.load_manifest(precision.AMD64_MANIFEST_PATH)
        primary_scalar, alternate_scalar = (item["body"]["evalmod"] for item in (primary, alternate))
        self.assertNotEqual(primary["body_sha256"], alternate["body_sha256"])
        self.assertEqual(primary["body"]["bootstrap_q"], alternate["body"]["bootstrap_q"])
        self.assertNotEqual(primary_scalar["coefficients_real"], alternate_scalar["coefficients_real"])
        with self.assertRaisesRegex(ValueError, "stale or unreviewed precision manifest"):
            precision.profile_digest(alternate, primary["body_sha256"])

    def test_reject_wrong_ratio_or_normalization(self):
        for field, replacement, failure in (
            ("log_message_ratio", 15, "LogMessageRatio"),
            ("scale_down_scale", str(1 << 40), "ScaleDown"),
            ("coefficient_wrap_factor", "1/2", "normalized coefficient factors"),
            ("chebyshev_offset", "0", "argument offset"),
        ):
            with self.subTest(field=field):
                source = strict_json(precision.MANIFEST_PATH.read_bytes())["body"]
                target = source["evalmod"] if field in source["evalmod"] else source
                target[field] = replacement
                with self.assertRaisesRegex(ValueError, failure):
                    precision.check_profile(source)

    def test_signed_interval_and_derivative(self):
        left, right = Fraction(-1, 7), Fraction(3, 13)
        a, b = precision.mul(precision.interval(left), precision.interval(right))
        self.assertLessEqual(Fraction(a, precision.FIXED_UNIT), left * right)
        self.assertGreaterEqual(Fraction(b, precision.FIXED_UNIT), left * right)
        # T_2(x/16) = 2(x/16)^2-1 on the Chebyshev coordinate |x/16| <= 9/8.
        first, second = precision.derivative_bounds([0, 0, 1], Fraction(9, 8), 16)
        self.assertEqual(first, Fraction(9, 32))
        self.assertEqual(second, Fraction(1, 64))


class PrecisionAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.request = precision.Request("contract", "standard", 11, 6, precision.COMPLEX_DOMAIN,
                                         Fraction(1), 2, Fraction(1 << 40), 1_000_000,
                                         Fraction(1, 1 << 40), "one refresh", "certified")
        self.mode = precision.Mode("eligible", "standard", 11, 6, precision.COMPLEX_DOMAIN,
                                   Fraction(1), 3, Fraction(1 << 40), 1000,
                                   Fraction(1, 1 << 45), "one refresh", "certified", 10)

    def test_admission_precedes_cost(self):
        cheap = replace(self.mode, name="cheap-tail-failure", mode_cost=1,
                        failure_probability_upper=Fraction("0.0012336232536552878"))
        case, rejected = precision.gated_case(self.request, [cheap, self.mode])
        self.assertEqual(rejected, {cheap.name: ["failure_budget"]})
        self.assertEqual(precision.expected_selection([case]), [{"case": "contract", "selected": "eligible"}])

    def test_applicable_contract_fields_gate_admission(self):
        for field, value, reason in (
            ("ring", "ci", "geometry"), ("log_n", 15, "geometry"), ("log_slots", 7, "geometry"),
            ("max_input_magnitude", Fraction(1, 2), "input_domain"),
            ("coordinate_system", precision.REAL_DOMAIN, "input_domain"),
            ("output_level", 1, "output_contract"), ("output_scale", Fraction(1 << 48), "output_contract"),
            ("error_units", None, "error_bound"), ("error_units", 2_000_000, "error_bound"),
            ("failure_probability_upper", None, "failure_budget"), ("failure_scope", "one stage", "failure_budget"),
            ("evidence_class", "conditional_scalar_enclosure", "evidence_class"),
        ):
            with self.subTest(field=field, value=value):
                self.assertEqual(precision.rejection_reasons(self.request, replace(self.mode, **{field: value})),
                                 [reason])


if __name__ == "__main__":
    unittest.main()
