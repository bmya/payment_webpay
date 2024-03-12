# -*- coding: utf-8 -*-
import logging
import pprint

import werkzeug

from odoo import http, fields, _
from odoo.exceptions import UserError, ValidationError
from odoo.http import request

_logger = logging.getLogger(__name__)

try:
    import urllib3
    urllib3.disable_warnings()
    pool = urllib3.PoolManager()
except:
    _logger.warning("No Load urllib3")


class WebpayController(http.Controller):
    _accept_url = '/payment/webpay/test/accept'
    _decline_url = '/payment/webpay/test/decline'
    _exception_url = '/payment/webpay/test/exception'
    _cancel_url = '/payment/webpay/test/cancel'

    def _webpay_form_get_tx_from_data(self, cr, uid, data, context=None):
        _logger.info('Webpay: entering form_get_tx with post data %s', pprint.pformat(data))  # debug
        reference, txn_id = data.get('item_number'), data.get('txn_id')
        if not reference or not txn_id:
            error_msg = _('Webpay: received data with missing reference (%s) or txn_id (%s)') % (reference, txn_id)
            _logger.warning(error_msg)
            raise ValidationError(error_msg)

        # find tx -> @TDENOTE use txn_id ?
        tx_ids = self.pool['payment.transaction'].search(cr, uid, [('reference', '=', reference)], context=context)
        if not tx_ids or len(tx_ids) > 1:
            error_msg = 'Webpay: received data for reference %s' % (reference)
            if not tx_ids:
                error_msg += '; no order found'
            else:
                error_msg += '; multiple order found'
            _logger.warning(error_msg)
            raise ValidationError(error_msg)
        return self.browse(cr, uid, tx_ids[0], context=context)

    def _webpay_form_validate(self, cr, uid, tx, data, context=None):
        _logger.info('Webpay: entering form_validate with post data %s', pprint.pformat(data))  # debug
        status = data.get('payment_status')
        res = {
            'provider_reference': data.get('txn_id'),
            'paypal_txn_type': data.get('payment_type'),
        }
        if status in ['Completed', 'Processed']:
            _logger.info('Validated Webpay payment for tx %s: set as done' % (tx.reference))
            res.update(state='done', date_validate=data.get('payment_date', fields.datetime.now()))
            return tx.write(res)
        elif status in ['Pending', 'Expired']:
            _logger.warning('Received notification for Webpay payment %s: set as pending' % (tx.reference))
            res.update(state='pending', state_message=data.get('pending_reason', ''))
            return tx.write(res)
        else:
            error = 'Received unrecognized status for Webpay payment %s: %s, set as error' % (tx.reference, status)
            _logger.warning(error)
            res.update(state='error', state_message=error)
            return tx.write(res)

    @http.route([
        '/payment/webpay/return/<model("payment.provider"):provider_id>',
        '/payment/webpay/test/return',
    ], type='http', auth='public', csrf=False, website=True, sitemap=False)
    def webpay_form_feedback(self, provider_id=None, **post):
        """ Webpay contacts using GET, at least for accept """
        _logger.info('Webpay: entering form_feedback with post data %s', pprint.pformat(post))  # debug
        try:
            post['provider_id'] = provider_id.id
            request.env['payment.transaction'].sudo()._handle_notification_data(provider_id.code, post)
        except:
            _logger.warning("err", exc_info=True)
            resp = False
            if not post.get('TBK_TOKEN'):
                raise UserError('Ha ocurrido un error al obtener la transacción desde Webpay')
        return werkzeug.utils.redirect('/payment/status')

    @http.route(['/payment/webpay/s2s/create_json'], type='json', auth='public', csrf=False, sitemap=False)
    def webpay_s2s_create_json(self, **kwargs):
        data = kwargs
        provider_id = int(data.get('provider_id'))
        provider = request.env['payment.provider'].browse(provider_id)
        new_id = provider.s2s_process(data)
        return new_id

    @http.route(['/payment/webpay/s2s/create'], type='http', auth='public', methods=["POST"], csrf=False, sitemap=False)
    def webpay_s2s_create(self, **post):
        provider_id = int(post.get('provider_id'))
        provider = request.env['payment.provider'].browse(provider_id)
        provider.s2s_process(post)
        return werkzeug.utils.redirect(post.get('return_url', '/'))

    @http.route(['/payment/webpay/s2s/feedback'], auth='none', csrf=False)
    def feedback(self, **kwargs):
        payment = request.env['payment.transaction']
        try:
            tx = payment._webpay_form_get_tx_from_data(kwargs)
            payment._webpay_s2s_validate(tx)
        except ValidationError:
            return 'ko'
        return 'ok'

    @http.route(['/payment/webpay/redirect'],  type='http', auth='public', methods=["POST"], csrf=False, website=True, sitemap=False)
    def redirect_webpay(self, **post):
        tx_id = int(post.get('tx_id'))
        tx = request.env['payment.transaction'].browse(tx_id)
        result = tx._send_payment_request()
        urequest = pool.request('GET', result['url'], {'token_ws': result['token']})
        resp = urequest.data
        values = {
            'webpay_redirect': resp.decode(),
        }
        return request.render('payment_webpay.webpay_redirect', values)
