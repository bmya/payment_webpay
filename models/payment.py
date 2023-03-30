# -*- coding: utf-'8' '-*-'
import logging
from datetime import datetime

from odoo.addons.payment import utils as payment_utils
from werkzeug import urls

from odoo import api, models, fields
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _
from odoo.addons.payment_webpay.const import WEBPAY_MODE, WEBPAY_TRANSACCION_TYPE, WEBPAY_STATUS, WEBPAY_STATUS_CODE


_logger = logging.getLogger(__name__)
try:
    from transbank.webpay.webpay_plus.transaction import Transaction
    from transbank.error.transaction_create_error import TransactionCreateError
except Exception as e:
    _logger.warning('No Load transbank: %s' %str(e))


class PaymentProviderWebpay(models.Model):
    _inherit = 'payment.provider'

    code = fields.Selection(selection_add=[('webpay', 'Webpay')], ondelete={'webpay': 'set default'} )
    webpay_commer_code = fields.Char(string='Commerce Code')
    webpay_api_key_secret = fields.Char(string='Api Secret Key')
    webpay_mode = fields.Selection(WEBPAY_MODE, string='Webpay Mode', default='normal')

    @api.onchange('webpay_mode')
    def verificar_webpay_mode(self):
        if self.webpay_mode == 'mall':
            ICPSudo = self.env['ir.config_parameter'].sudo()
            if not ICPSudo.get_param('webpay.commerce_code')\
            or not ICPSudo.get_param('webpay.private_key')\
            or not ICPSudo.get_param('webpay.public_cert')\
            or not ICPSudo.get_param('webpay.cert'):
                raise UserError('No hay configuración definida para Mall')

    def _get_client(self,):
        if self.state == 'enabled':
            return Transaction().configure_for_production(self.webpay_commer_code, self.webpay_api_key_secret)
        return Transaction().configure_for_testing()

    def _webpay_make_request(self, payload=None, method='GET'):
        client = self._get_client()
        fees = payload.get('fees', 0.0) or 0
        amount = (float(payload['amount']) + float(fees))
        currency = self.env['res.currency'].search([('name', '=', payload.get('currency', 'CLP'))])
        if self.force_currency and currency != self.force_currency_id:
            amount = currency._convert(amount, self.force_currency_id, self.company_id, datetime.now())
            currency = self.force_currency_id
        return_url = urls.url_join(self.get_base_url(), '/payment/webpay/return/'+str(self.id))
        return client.create(
            payload['item_name'],
            payload['item_number'],
            currency.round(amount),
            return_url
        )


class PaymentTransactionWebpay(models.Model):
    _inherit = 'payment.transaction'

    webpay_transaccion_type = fields.Selection(WEBPAY_TRANSACCION_TYPE, string='Webpay Tipo Transacción')
    webpay_token = fields.Char(string='Webpay Token')
    webpay_date = fields.Datetime(string='Webpay Date', readonly=True)

    @api.model
    def _compute_reference(self, provider_code, prefix=None, separator='-', **kwargs):
        if provider_code != 'webpay':
            return super()._compute_reference(provider_code, prefix=prefix, **kwargs)
        if not prefix:
            prefix = self.sudo()._compute_reference_prefix(provider_code, separator, **kwargs) or None
        prefix = payment_utils.singularize_reference_prefix(prefix=prefix, max_length=40)
        return super()._compute_reference(provider_code, prefix=prefix, **kwargs)

    def _get_specific_rendering_values(self, processing_values):
        res = super()._get_specific_rendering_values(processing_values)
        if self.provider_code != 'webpay':
            return res
        return_url = urls.url_join(self.provider_id.get_base_url(), '/payment/webpay/final')
        api_url = urls.url_join(self.provider_id.get_base_url(), '/payment/webpay/redirect')
        rendering_values = {
            'business': self.company_id.name,
            'item_name': self.reference.split('-')[0],
            'item_number': self.reference,
            'amount': self.amount,
            'currency_code': self.currency_id.name,
            'address1': self.partner_address or '',
            'city': self.partner_city or '',
            'country': self.partner_country_id.code or '',
            'email': self.partner_email or '',
            'return_url': return_url,
            'api_url': api_url,
            'tx_id': self.id,
        }
        return rendering_values

    def _getTransaction(self, provider_id, token):
        '''
            _getTransaction
            Permite obtener el resultado de la transaccion una vez que
            Webpay ha resuelto su autorizacion financiera.
        '''
        client = provider_id._get_client()
        response = client.commit(token)
        return response

    def _get_tx_from_notification_data(self, provider_code, notification_data):
        tx = super()._get_tx_from_notification_data(provider_code, notification_data)
        if provider_code != 'webpay' or len(tx) == 1:
            return tx
        reference = notification_data.get('token_ws')
        if not reference:
            raise ValidationError('Webpay Pago: ' + _('Received data with missing reference.'))
        provider_id = self.env['payment.provider'].browse(notification_data.get('provider_id', ''))
        response = self._getTransaction(provider_id, notification_data.get('token_ws'))
        tx = self.sudo().search([('reference', '=', response.get('session_id', False))])
        if not tx:
            raise ValidationError('Webpay: ' + _('No transaction found matching reference %s.', reference))
        return tx

    def _send_payment_request(self):
        super()._send_payment_request()
        if self.provider_code != 'webpay':
            return False
        return_url = urls.url_join(self.provider_id.get_base_url(), '/payment/webpay/final')
        data = {
            'business': self.company_id.name,
            'item_name': self.reference.split('-')[0],
            'item_number': self.reference,
            'amount': self.amount,
            'currency_code': self.currency_id.name,
            'address1': self.partner_address or '',
            'city': self.partner_city or '',
            'country': self.partner_country_id.code or '',
            'email': self.partner_email or '',
            'return_url': return_url
        }
        return self.provider_id._webpay_make_request(data)

    def _process_notification_data(self, notification_data):
        super()._process_notification_data(notification_data)
        if self.provider_code != 'webpay':
            return
        provider_id = self.env['payment.provider'].browse(notification_data.get('provider_id', ''))
        response = self._getTransaction(provider_id, notification_data.get('token_ws'))
        transaction_status = response.get('vci', False)
        if not transaction_status:
            raise ValidationError('Webpay: No se recibió el estado de la trasacción.')
        self.provider_reference = response.get('session_id', '')
        self.webpay_transaccion_type = response.get('payment_type_code', '')
        self.webpay_date = datetime.strptime(response.get('transaction_date', ''), '%Y-%m-%dT%H:%M:%S.%fZ').strftime('%Y-%m-%d %H:%M:%S')
        response_code = response.get('response_code')
        # Verify the notification data.
        if response_code == 0:
            self._set_done('Webpay: {}'.format(WEBPAY_STATUS_CODE.get(response_code)))
        elif response_code in [-6, -7]:
            self._set_pending()
        elif response_code in [-1, -4, -8]:
            self._set_canceled('Webpay: {}'.format(WEBPAY_STATUS_CODE.get(response_code)))
        else:
            self._set_error('Webpay: {}'.format(WEBPAY_STATUS_CODE.get(response_code)))
