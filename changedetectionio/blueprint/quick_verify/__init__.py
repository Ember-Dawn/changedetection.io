"""Lightweight authenticated verification page using the existing manual browser backend."""
import os
from flask import Blueprint, abort, current_app, jsonify, make_response, render_template, request
from flask_login import current_user
from changedetectionio.product_extraction.viewport import desktop_viewport


def construct_blueprint(datastore):
    blueprint = Blueprint('quick_verify', __name__, template_folder='templates', static_folder='static')

    @blueprint.route('/<watch_uuid>', methods=['GET'])
    def index(watch_uuid):
        settings = datastore.data['settings']['application']
        if not (settings.get('password') or os.getenv('SALTED_PASS')) or current_app.config.get('LOGIN_DISABLED'):
            abort(403, description='Quick Verify requires WebUI password authentication')
        if not current_user.is_authenticated:
            # Normal global Flask login handler redirects to the original URL.
            from flask import redirect, url_for
            return redirect(url_for('login', redirect='/verify/' + watch_uuid))
        from changedetectionio.blueprint.manual_browser import _MANUAL_AVAILABLE
        if not _MANUAL_AVAILABLE:
            abort(404)
        watch = datastore.data['watching'].get(watch_uuid)
        if not watch:
            abort(404)
        backend = watch.get_fetch_backend
        if backend == 'system':
            backend = settings.get('fetch_backend')
        if backend != 'html_cloakbrowser_shared':
            abort(400, description='Quick Verify requires shared CloakBrowser')
        test_mode = request.args.get('test') == '1'
        response = make_response(render_template('quick-verify.html', test_mode=test_mode, watch_uuid=watch_uuid,
                                                 watch_title=watch.label or watch.get('title') or watch.get('url'),
                                                 needs_attention=bool(watch.get('manual_attention_reason')),
                                                 fixed_viewport=desktop_viewport()))
        response.headers['Cache-Control'] = 'no-store, private'
        return response

    @blueprint.route('/<watch_uuid>/test-notification', methods=['POST'])
    def test_notification(watch_uuid):
        if request.args.get('test') != '1':
            abort(404)
        settings = datastore.data['settings']['application']
        if not (settings.get('password') or os.getenv('SALTED_PASS')) or current_app.config.get('LOGIN_DISABLED'):
            abort(403, description='Quick Verify requires WebUI password authentication')
        if not current_user.is_authenticated:
            abort(401, description='WebUI login required')
        watch = datastore.data['watching'].get(watch_uuid)
        if not watch:
            abort(404)
        backend = watch.get_fetch_backend
        if backend == 'system':
            backend = settings.get('fetch_backend')
        if backend != 'html_cloakbrowser_shared':
            abort(400, description='Quick Verify requires shared CloakBrowser')

        # Reuse the production verification message builder and queue, but omit
        # delivery-state tokens so this test cannot mutate Watch health state.
        from changedetectionio.flask_app import notification_q
        from changedetectionio.notification_service import create_notification_service
        kind = watch.get('manual_attention_reason')
        if kind not in ('Google verification', 'Cloudflare verification'):
            kind = 'Google verification'
        try:
            queued = create_notification_service(datastore, notification_q).send_verification_state_notification(
                watch_uuid, kind, test=True)
        except Exception:
            current_app.logger.exception('Could not queue Quick Verify test notification for Watch %s', watch_uuid)
            return jsonify({'error': '发送测试消息失败，请检查通知日志。'}), 500
        if not queued:
            return jsonify({'error': '该 Watch 没有可用的 Telegram 通知目标，或通知已静音。'}), 400
        response = jsonify({'message': '测试 Telegram 消息已加入发送队列。'})
        response.headers['Cache-Control'] = 'no-store, private'
        return response

    return blueprint
