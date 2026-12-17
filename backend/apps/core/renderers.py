from decimal import Decimal

from rest_framework.renderers import JSONRenderer
from rest_framework.utils.encoders import JSONEncoder


class DecimalSafeEncoder(JSONEncoder):
    """Emit Decimals as exact strings ("12.50") so money never passes through floating point."""

    def default(self, obj):
        if isinstance(obj, Decimal):
            return format(obj, "f")
        return super().default(obj)


class DecimalSafeJSONRenderer(JSONRenderer):
    encoder_class = DecimalSafeEncoder
