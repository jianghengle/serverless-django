from ..models.subscription_model import SubscriptionModel
from ..models.payment_model import PaymentModel
from ..my_http import MyError, user_required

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
    data = req.body
    subscription = SubscriptionModel.get(data['subscriptionId'])
    if user.id != subscription.userId:
        raise MyError('Only owner can delete!')
    if subscription.status != 'Not started':
        raise MyError('Only not-started subscription can be deleted!')
    SubscriptionModel.delete(subscription.id)
    return {'ok': True}

@user_required
def get_subscription(req, sub_id):
    subscription = SubscriptionModel.get(sub_id)
    return subscription.data

@user_required
def update_name(req, sub_id):
    new_name = req.body['name']
    subscription = SubscriptionModel.update(sub_id, {'name': new_name})
    return subscription.data

@user_required
def get_sub_payments(req, sub_id):
    payments_data = []
    for p in PaymentModel.get_subscription_payments(sub_id):
        if p.status == 'Paid':
            payments_data.append(p.data)
    return payments_data
