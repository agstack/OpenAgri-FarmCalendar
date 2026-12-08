"""Admin settings for the AdminMenuMaster model."""

from django.contrib import admin

from farm_management.models.base import AdminMenuMaster


@admin.register(AdminMenuMaster)
class AdminMenuMasterAdmin(admin.ModelAdmin):
    """Admin list of AdminMenuMaster records: menu name, order, icon, route, access, status and dates."""
    list_display = ('menu_name', 'menu_order', 'menu_icon', 'menu_route', 'menu_access', 'status', 'deleted',
                    'created_at', 'updated_at')

    def has_module_permission(self, request):
        """Shows this section of the admin to superusers only."""
        return request.user.is_superuser
