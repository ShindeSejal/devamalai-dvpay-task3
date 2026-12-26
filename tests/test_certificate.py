import unittest
from decimal import Decimal as D

from certificate import calculate_payment


class CertificateTests(unittest.TestCase):
    def test_ten_kg(self):
        self.assertEqual(calculate_payment(D("10")), D("245.00"))

    def test_zero_kg(self):
        self.assertEqual(calculate_payment(D("0")), D("0.00"))

    def test_half_paise_is_rounded_up(self):
        self.assertEqual(calculate_payment(D("0.01")), D("0.25"))
