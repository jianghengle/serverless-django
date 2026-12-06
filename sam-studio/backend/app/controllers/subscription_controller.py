from ..models.subscription_model import SubscriptionModel
from ..models.payment_model import PaymentModel
from urllib.parse import urlsplit

from ..models.app_model import AppModel, APP_STATUSES
from ..my_http import MyError, user_required


MAX_URL_LENGTH = 2048
MAX_DEV_BOX_STATUS_LENGTH = 100


def _https_url(value, name):
    """A cleaned https:// URL, or a 400. Only https is accepted, so a stored URL can never be a javascript:
    link, and the server never calls anything but a web address."""
    if not isinstance(value, str):
        raise MyError(name + ' must be a string', 400)
    value = value.strip()
    parts = urlsplit(value) if len(value) <= MAX_URL_LENGTH else None
    if not parts or parts.scheme != 'https' or not parts.hostname or any(c.isspace() for c in value):
        raise MyError('Invalid ' + name + ': it must be an https:// URL', 400)
    return value


def _get_subscription(sub_id):
    """The subscription, or a 404 (SubscriptionModel.get returns None for an unknown id)."""
    subscription = SubscriptionModel.get(sub_id) if sub_id else None
    if not subscription:
        raise MyError('No such subscription', 404)
    return subscription


@user_required
def get_user_subscriptions(req):
    subscriptions = SubscriptionModel.get_user_subscriptions(req.user.id)
    return [sub.data for sub in subscriptions]

@user_required
def create_subscription(req):
    subscription = SubscriptionModel.create_new(req.user.id)
    return subscription.data

@user_required
def delete_subscription(req):
    user = req.user
    data = req.body if isinstance(req.body, dict) else {}
    if not data.get('subscriptionId'):
        raise MyError('subscriptionId is required', 400)
    subscription = _get_subscription(data['subscriptionId'])
    if user.id != subscription.userId:
        raise MyError('Only owner can delete!', 403)
    if subscription.status != 'Not started':
        raise MyError('Only not-started subscription can be deleted!', 409)
    SubscriptionModel.delete(subscription.id)
    return {'ok': True}

@user_required
def get_subscription(req, sub_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see!', 403)
    return subscription.data

@user_required
def update_name(req, sub_id):
    body = req.body if isinstance(req.body, dict) else {}
    new_name = body.get('name')
    if not isinstance(new_name, str):
        raise MyError('name is required', 400)
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can update!', 403)
    subscription.name = new_name
    subscription.save()
    return subscription.data

@user_required
def get_sub_payments(req, sub_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see payments!', 403)
    payments_data = []
    for p in PaymentModel.get_subscription_payments(sub_id):
        if p.status == 'Paid':
            payments_data.append(p.data)
    return payments_data

@user_required
def get_sub_app(req, sub_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see app!', 403)
    if not subscription.appId:
        raise MyError('No app!', 404)
    app = AppModel.get(subscription.appId)
    if not app:
        raise MyError('No such app: ' + subscription.appId, 404)
    data = app.data
    data['devBoxStatus'] = app.get_dev_box_status(req.user.token)
    return data

@user_required
def check_sub_app(req, sub_id, app_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see app!', 403)
    if subscription.is_expired():
        raise MyError('Subscription has expired!', 403)
    if subscription.appId != app_id:
        raise MyError('Subscription does not have the app: ' + app_id, 403)
    app = AppModel.get(app_id)
    if not app:
        raise MyError('No such app: ' + app_id, 404)
    return {'ok': True}

@user_required
def update_sub_app_dev_box(req, sub_id, app_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see app!', 403)
    if subscription.is_expired():
        raise MyError('Subscription has expired!', 403)
    if subscription.appId != app_id:
        raise MyError('Subscription does not have the app: ' + app_id, 403)
    app = AppModel.get(app_id)
    if not app:
        raise MyError('No such app: ' + app_id, 404)
    dev_box = app.devBox if app.devBox else {}
    body = req.body if isinstance(req.body, dict) else {}
    url = dev_box.get('url')
    status = dev_box.get('status')
    if 'url' in body:   # null clears it
        url = None if body['url'] is None else _https_url(body['url'], 'url')
    if 'status' in body:   # null clears it; any text is a status the dev box server wants to show
        status = body['status']
        if status is not None:
            if not isinstance(status, str) or not status.strip() or len(status) > MAX_DEV_BOX_STATUS_LENGTH:
                raise MyError('Invalid dev box status', 400)
            status = status.strip()
    app.devBox = {'url': url, 'status': status}
    app.save()
    return {'ok': True}

@user_required
def update_sub_app(req, sub_id, app_id):
    subscription = _get_subscription(sub_id)
    if req.user.id != subscription.userId:
        raise MyError('Only owner can see app!', 403)
    if subscription.is_expired():
        raise MyError('Subscription has expired!', 403)
    if subscription.appId != app_id:
        raise MyError('Subscription does not have the app: ' + app_id, 403)
    app = AppModel.get(app_id)
    if not app:
        raise MyError('No such app: ' + app_id, 404)
    body = req.body if isinstance(req.body, dict) else {}
    if 'status' in body:
        status = body['status']
        if not isinstance(status, str) or status not in APP_STATUSES:
            raise MyError('Invalid app status; it must be one of: ' + ', '.join(APP_STATUSES), 400)
        app.status = status
    if 'url' in body:
        app.url = _https_url(body['url'], 'app url')
    app.save()
    return {'ok': True}
