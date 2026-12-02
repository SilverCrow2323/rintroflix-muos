import unittest

from rintroflix.addons import _constraint_parts, _satisfies


class AddonVersionConstraintTests(unittest.TestCase):
    def test_compatible_release_with_two_components_allows_minor_updates(self):
        self.assertTrue(_satisfies("1.9.9", "~=1.2"))
        self.assertTrue(_satisfies("1.2.0", "~=1.2"))
        self.assertFalse(_satisfies("2.0.0", "~=1.2"))

    def test_compatible_release_with_three_components_pins_minor_line(self):
        self.assertTrue(_satisfies("1.2.99", "~=1.2.3"))
        self.assertTrue(_satisfies("1.2.3", "~=1.2.3"))
        self.assertFalse(_satisfies("1.3.0", "~=1.2.3"))

    def test_compatible_release_requires_at_least_two_components(self):
        self.assertIsNone(_constraint_parts("~=1"))
        self.assertFalse(_satisfies("1.5.0", "~=1"))

    def test_existing_comparison_operators_keep_their_boundaries(self):
        self.assertTrue(_satisfies("2.0.0", ">=1.9"))
        self.assertTrue(_satisfies("1.9.9", "<2.0"))
        self.assertTrue(_satisfies("1.2.0", "==1.2"))

    def test_version_suffixes_and_non_string_values_fail_closed(self):
        self.assertFalse(_satisfies("1.2.3-beta", "==1.2.3"))
        self.assertFalse(_satisfies("1.2.3+build7", "==1.2.3"))
        self.assertFalse(_satisfies(None, ">=0"))
        self.assertFalse(_satisfies(1, ">=0"))

    def test_non_string_constraint_values_are_not_coerced(self):
        for constraint in (0, 1, True, [], {}):
            with self.subTest(constraint=constraint):
                self.assertIsNone(_constraint_parts(constraint))
                self.assertFalse(_satisfies("1.0", constraint))

    def test_malformed_constraints_and_bool_values_fail_closed(self):
        for constraint in ("~=1", ">=1.2.3rc1", "==", [], None, True):
            with self.subTest(constraint=constraint):
                self.assertFalse(_satisfies("1.2.3", constraint))
        for version in (True, [], {}, " 1.2.3", "1.2.3 "):
            with self.subTest(version=version):
                self.assertFalse(_satisfies(version, ">=1"))


    def test_numeric_version_components_are_bounded(self):
        huge = "9" * 11
        self.assertIsNone(_constraint_parts(">=" + huge))
        self.assertFalse(_satisfies(huge, ">=1"))
        self.assertFalse(_satisfies("1." + huge, ">=1"))

    def test_ten_digit_version_component_remains_supported(self):
        self.assertTrue(_satisfies("9999999999.1", ">=9999999999"))
        self.assertIsNone(_constraint_parts(">=" + "9" * 11))


if __name__ == "__main__":
    unittest.main()
