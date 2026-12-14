# Copyright 2026 Philisa
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged

from ..hooks import post_init_hook

STANDARD_LINE = ("price_subtotal", "price_total")
STANDARD_ORDER = ("amount_untaxed", "amount_tax", "amount_total")


@tagged("post_install", "-at_install")
class TestPostInitHook(TransactionCase):
    """Installation on a database which already has orders."""

    def _order(self, tax, *discounts):
        return self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "order_line": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "price_unit": 100.0,
                            "discount": discount or 0.0,
                            "tax_ids": [Command.set(tax.ids)],
                        }
                    )
                    for discount in discounts
                ]
                + [Command.create({"display_type": "line_note", "name": "Note"})],
            }
        )

    def test_existing_orders(self):
        # a database without chart of accounts has no fiscal country
        self.env.company.account_fiscal_country_id = self.env.ref("base.be")
        group = self.env["account.tax.group"].create({"name": "Hook group"})
        tax = self.env["account.tax"].create(
            {
                "name": "Hook 20%",
                "amount": 20.0,
                "amount_type": "percent",
                "type_tax_use": "sale",
                "price_include_override": "tax_excluded",
                "tax_group_id": group.id,
            }
        )
        self.partner = self.env["res.partner"].create({"name": "Customer hook"})
        self.product = self.env["product.product"].create(
            {"name": "Product hook", "type": "consu"}
        )
        mixed = self._order(tax, 0.0, None, 10.0, -5.0)
        surcharge = self._order(tax, -10.0)
        plain = self._order(tax, 0.0)
        empty = self.env["sale.order"].create({"partner_id": self.partner.id})
        orders = mixed | surcharge | plain | empty
        lines = orders.order_line
        self.env.flush_all()
        # state of a database where the module has never been installed
        self.env.cr.execute(
            """UPDATE sale_order_line SET price_subtotal_no_discount = NULL,
                   price_total_no_discount = NULL, discount_subtotal = NULL,
                   discount_total = NULL WHERE id IN %s""",
            [tuple(lines.ids)],
        )
        self.env.cr.execute(
            """UPDATE sale_order SET price_subtotal_no_discount = NULL,
                   price_total_no_discount = NULL, discount_subtotal = NULL,
                   discount_total = NULL WHERE id IN %s""",
            [tuple(orders.ids)],
        )
        self.env.cr.execute(
            "UPDATE sale_order_line SET discount = NULL WHERE id = %s",
            [mixed.order_line[1].id],
        )
        self.env.invalidate_all()
        before_lines = [[line[name] for name in STANDARD_LINE] for line in lines]
        before_orders = [[order[name] for name in STANDARD_ORDER] for order in orders]

        post_init_hook(self.env)

        self.assertEqual(
            [[line[name] for name in STANDARD_LINE] for line in lines], before_lines
        )
        self.assertEqual(
            [[order[name] for name in STANDARD_ORDER] for order in orders],
            before_orders,
        )
        self.env.cr.execute(
            """SELECT count(*) FROM sale_order_line
                WHERE id IN %s AND display_type IS NULL
                  AND (price_subtotal_no_discount IS NULL
                       OR price_total_no_discount IS NULL
                       OR discount_subtotal IS NULL
                       OR discount_total IS NULL)""",
            [tuple(lines.ids)],
        )
        self.assertEqual(self.env.cr.fetchone()[0], 0)
        expected = [(400.0, 5.0), (100.0, -10.0), (100.0, 0.0), (0.0, 0.0)]
        for order, (no_discount, discount) in zip(orders, expected, strict=True):
            self.assertAlmostEqual(order.price_subtotal_no_discount, no_discount)
            self.assertAlmostEqual(order.discount_subtotal, discount)
            self.assertAlmostEqual(
                order.price_subtotal_no_discount - order.discount_subtotal,
                order.amount_untaxed,
            )
