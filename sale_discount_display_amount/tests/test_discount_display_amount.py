# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDiscountDisplay(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.tax15 = cls.env["account.tax"].create(
            {
                "name": "Test 15% excluded",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "price_include_override": "tax_excluded",
            }
        )
        cls.product = cls.env["product.product"].create(
            {"name": "Product TEST", "type": "consu"}
        )
        cls.partner = cls.env["res.partner"].create({"name": "Customer TEST"})

    def _order(self, discount=0.0):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "price_unit": 30.75,
                            "tax_ids": [Command.set(self.tax15.ids)],
                            "discount": discount,
                        }
                    )
                ],
            }
        )

    def test_sale_discount_value(self):
        order = self._order(discount=10)
        line = order.order_line
        self.assertAlmostEqual(line.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(line.price_total_no_discount, 35.36)
        self.assertAlmostEqual(line.discount_total, 3.53)
        self.assertAlmostEqual(order.price_subtotal_no_discount, 30.75)
        self.assertAlmostEqual(order.price_total_no_discount, 35.36)
        self.assertAlmostEqual(order.discount_total, 3.53)
        self.assertAlmostEqual(order.discount_subtotal, 3.07)

    def test_sale_without_discount_value(self):
        order = self._order()
        line = order.order_line
        self.assertEqual(line.price_total_no_discount, line.price_total)
