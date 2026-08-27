import json
import logging
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from odoo import api, fields, models, _
from odoo.exceptions import UserError


_logger = logging.getLogger(__name__)


class ResCurrency(models.Model):
    _inherit = 'res.currency'

    api_enabled = fields.Boolean(
        string="Actualizar desde API",
        help="Actualiza automáticamente la cotización de esta moneda desde DólarAPI.",
    )

    api_source = fields.Selection(
        selection=[
            ('oficial', 'Dólar Oficial'),
            ('mayorista', 'Dólar Mayorista'),
        ],
        string="Fuente API",
        default='oficial',
    )

    api_value = fields.Selection(
        selection=[
            ('compra', 'Compra'),
            ('venta', 'Venta'),
        ],
        string="Valor API",
        default='venta',
    )

    def _get_dolar_api_url(self):
        self.ensure_one()

        return f"https://dolarapi.com/v1/dolares/{self.api_source}"

    def _get_dolar_api_rate(self):
        self.ensure_one()

        url = self._get_dolar_api_url()

        try:
            request = Request(
                url,
                headers={
                    'User-Agent': 'Odoo',
                    'Accept': 'application/json',
                },
            )

            with urlopen(request, timeout=10) as response:
                if response.status != 200:
                    raise UserError(_(
                        "DólarAPI devolvió el código HTTP %s.",
                        response.status,
                    ))

                data = json.loads(response.read().decode('utf-8'))

        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            _logger.exception(
                "Error consultando DólarAPI para %s",
                self.display_name,
            )
            raise UserError(_(
                "No se pudo obtener la cotización de DólarAPI.\n%s",
                error,
            ))

        value = data.get(self.api_value)

        if value is None:
            raise UserError(_(
                "DólarAPI no devolvió el valor '%s'.",
                self.api_value,
            ))

        update_date = data.get('fechaActualizacion')

        if not update_date:
            raise UserError(_(
                "DólarAPI no devolvió fechaActualizacion."
            ))

        # La API devuelve ISO 8601, por ejemplo:
        # 2026-08-14T18:00:00.000Z
        update_datetime = datetime.fromisoformat(
            update_date.replace('Z', '+00:00')
        )

        return {
            'value': float(value),
            'date': update_datetime.date(),
            'raw': data,
        }

    def _update_api_rate(self):
        self.ensure_one()

        if not self.api_enabled:
            return False

        result = self._get_dolar_api_rate()

        rate_date = result['date']
        api_value = result['value']

        if api_value <= 0:
            raise UserError(_(
                "DólarAPI devolvió una cotización inválida: %s",
                api_value,
            ))

        # DólarAPI devuelve ARS por USD.
        #
        # API: 1 USD = 1510 ARS
        # Odoo rate: 1 / 1510
        technical_rate = 1.0 / api_value

        Rate = self.env['res.currency.rate']

        companies = self.env['res.company'].search([
            ('active', '=', True),
        ])

        rates = Rate.browse()

        for company in companies:
            existing_rate = Rate.search([
                ('currency_id', '=', self.id),
                ('company_id', '=', company.id),
                ('name', '=', rate_date),
            ], limit=1)

            if existing_rate:
                _logger.info(
                    "Ya existe cotización para %s del %s en la empresa %s. "
                    "No se crea otra.",
                    self.display_name,
                    rate_date,
                    company.display_name,
                )
                rates |= existing_rate
                continue

            rate = Rate.create({
                'currency_id': self.id,
                'company_id': company.id,
                'name': rate_date,
                'rate': technical_rate,
            })

            rates |= rate

            _logger.info(
                "Cotización API creada para %s: empresa=%s, fecha=%s, "
                "valor API=%s, rate Odoo=%s, fuente=%s, valor=%s",
                self.display_name,
                company.display_name,
                rate_date,
                api_value,
                technical_rate,
                self.api_source,
                self.api_value,
            )

        return rates

    @api.model
    def _cron_update_api_rates(self):
        currencies = self.search([
            ('api_enabled', '=', True),
            ('active', '=', True),
        ])

        for currency in currencies:
            try:
                currency._update_api_rate()
            except Exception:
                _logger.exception(
                    "Error actualizando cotización API de %s",
                    currency.display_name,
                )

        return True