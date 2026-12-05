from .model import Model

APP_STATUSES = ['Creating', 'Initializing', 'Active']

class AppModel(Model):
    TableName = 'sam-studio-apps'
    GSIs = {}
    Fields = [
        ('id', 'str'),
        ('name', 'str', 'required'),
        ('status', 'enum', APP_STATUSES),
        ('url', 'string'),
        ('devBoxes', 'obj'),
        ('createdAt', 'timestamp', 'auto-create'),
        ('updatedAt', 'timestamp', 'auto-update'),
    ]
