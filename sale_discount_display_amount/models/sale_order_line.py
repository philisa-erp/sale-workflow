# Copyright 2018 ACSONE SA/NV
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    discount_total = fields.Monetary(
        compute="_compute_amount",
        store=True,
        precompute=True,
    )
    discount_subtotal = fields.Monetary(
        compute="_compute_amount",
        store=True,
        precompute=True,
    )
    price_subtotal_no_discount = fields.Monetary(
        compute="_compute_amount",
        string="Subtotal Without Discount",
        store=True,
        precompute=True,
    )
    price_total_no_discount = fields.Monetary(
        compute="_compute_amount",
        string="Total Without Discount",
        store=True,
        precompute=True,
    )

    def _update_discount_display_fields(self):
        """Amounts of the lines without their discount.

        The computation without discount goes through the tax engine on the same
        basis as the standard amounts of the line (tax mode of the order,
        rounding method of the company, partner), so that the discount is the
        difference of two comparable amounts. A surcharge (negative discount)
        gives a negative discount amount.
        """
        AccountTax = self.env["account.tax"]
        for line in self:
            price_subtotal_no_discount = line.price_subtotal
            price_total_no_discount = line.price_total
            if line.discount:
                company = line.company_id or self.env.company
                base_line = line._prepare_base_line_for_taxes_computation(discount=0.0)
                AccountTax._add_tax_details_in_base_line(base_line, company)
                AccountTax._round_base_lines_tax_details([base_line], company)
                tax_details = base_line["tax_details"]
                price_subtotal_no_discount = tax_details["total_excluded_currency"]
                price_total_no_discount = tax_details["total_included_currency"]
            line.update(
                {
                    "discount_total": price_total_no_discount - line.price_total,
                    "discount_subtotal": price_subtotal_no_discount
                    - line.price_subtotal,
                    "price_subtotal_no_discount": price_subtotal_no_discount,
                    "price_total_no_discount": price_total_no_discount,
                }
            )

    @api.model
    def _get_compute_amount_depends(self):
        return ["product_uom_qty", "discount", "price_unit", "tax_ids"]

    @api.depends(lambda self: self._get_compute_amount_depends())
    def _compute_amount(self):
        res = super()._compute_amount()
        self._update_discount_display_fields()
        return res
