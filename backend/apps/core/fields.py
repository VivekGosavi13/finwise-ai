from rest_framework import serializers


class UserOwnedField(serializers.PrimaryKeyRelatedField):
    """Related field restricted to objects owned by request.user (prevents cross-user references)."""

    def get_queryset(self):
        request = self.context.get("request")
        qs = super().get_queryset()
        if request is None or not request.user.is_authenticated:
            return qs.none()
        return qs.filter(user=request.user)
