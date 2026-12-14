# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDiscountDisplay(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # a database without chart of accounts has no fiscal country
        cls.env.company.account_fiscal_country_id = cls.env.ref("base.be")
        cls.tax_group = cls.env["account.tax.group"].create({"name": "Test group"})
        cls.tax15 = cls.env["account.tax"].create(
            {
                "name": "Test 15% excluded",
                "amount": 15.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "price_include_override": "tax_excluded",
                "tax_group_id": cls.tax_group.id,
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

    def _tax20(self, **values):
        return self.env["account.tax"].create(
            {
                "name": f"Test 20% {values}",
                "amount": 20.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "tax_group_id": self.tax_group.id,
                **values,
            }
        )

    def _two_lines(self, tax, prices, discounts=(10.0, 0.0), **values):
        """2 units of the first price and 1 unit of the second one."""
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                **values,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "product_uom_qty": quantity,
                            "price_unit": price,
                            "discount": discount,
                            "tax_ids": [Command.set(tax.ids)],
                        }
                    )
                    for quantity, price, discount in zip(
                        (2.0, 1.0), prices, discounts, strict=True
                    )
                ],
            }
        )

    def assert_discount(self, order, subtotal_no_discount, discount_subtotal):
        self.assertAlmostEqual(order.price_subtotal_no_discount, subtotal_no_discount)
        self.assertAlmostEqual(order.discount_subtotal, discount_subtotal)
        self.assertAlmostEqual(
            order.price_subtotal_no_discount - order.discount_subtotal,
            order.amount_untaxed,
        )
        self.assertAlmostEqual(
            order.price_total_no_discount - order.discount_total, order.amount_total
        )

    def test_discount_price_excluded_tax(self):
        tax = self._tax20(price_include_override="tax_excluded")
        order = self._two_lines(tax, (100.0, 50.0))
        self.assert_discount(order, 250.0, 20.0)
        self.assertAlmostEqual(order.discount_total, 24.0)

    def test_discount_price_included_tax(self):
        tax = self._tax20(price_include_override="tax_included")
        order = self._two_lines(tax, (120.0, 60.0))
        self.assert_discount(order, 250.0, 20.0)

    def test_discount_order_in_tax_included_mode(self):
        """The amounts without discount follow the tax mode of the order."""
        excluded = self._tax20(price_include_override="tax_excluded")
        order = self._two_lines(
            excluded, (100.0, 50.0), document_tax_mode="tax_included"
        )
        self.assert_discount(order, 250.0, 20.0)
        follows_order = self._tax20()
        order = self._two_lines(
            follows_order, (120.0, 60.0), document_tax_mode="tax_included"
        )
        self.assert_discount(order, 250.0, 20.0)

    def test_discount_removed(self):
        tax = self._tax20(price_include_override="tax_excluded")
        order = self._two_lines(tax, (100.0, 50.0))
        line = order.order_line[0]
        line.discount = 0.0
        self.assertEqual(line.discount_total, 0.0)
        self.assertEqual(line.discount_subtotal, 0.0)
        self.assertEqual(order.discount_total, 0.0)
        self.assertEqual(order.discount_subtotal, 0.0)
        self.assert_discount(order, 250.0, 0.0)

    def test_surcharge_counts_against_discount(self):
        tax = self._tax20(price_include_override="tax_excluded")
        order = self._two_lines(tax, (100.0, 100.0), discounts=(-10.0, 5.0))
        self.assert_discount(order, 300.0, -15.0)
