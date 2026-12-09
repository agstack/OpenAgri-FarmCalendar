"""The farms page: list, add, edit and delete farms."""

import json
import logging

from django.contrib import messages
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.db import DatabaseError, IntegrityError
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.generic import TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin

from farm_management.models import Farm
from farm_management.forms import FarmForm

from farm_management.constants import ERROR_PROCESSING

logger = logging.getLogger(__name__)


@method_decorator(never_cache, name='dispatch')
class FarmView(LoginRequiredMixin, TemplateView):
    """The farms page: a table of the farms that are not deleted and a form to add or edit one.

    Sign-in is required and the page is never cached.
    """
    template_name = "farm_management/farm_master.html"
    success_url = reverse_lazy('farms')

    def get_context_data(self, **kwargs):
        """Adds the farms that are not deleted as JSON, with their contact and address fields, to the page context."""
        context = super().get_context_data(**kwargs)

        farms = Farm.active_objects.all()

        # Custom serialization to include related fields
        farms_data = []
        for farm in farms:
            farm_data = {
                "model": "farm_management.farmmaster",
                "pk": str(farm.pk),
                "fields": {
                    "name": farm.name,
                    "description": farm.description,
                    "administrator": farm.administrator,
                    "contact_person_firstname": farm.contact_person_firstname,
                    "contact_person_lastname": farm.contact_person_lastname,
                    "telephone": farm.telephone,
                    "vat_id": farm.vat_id,
                    "status": farm.status,
                    "created_at": farm.created_at.isoformat(),
                    "updated_at": farm.updated_at.isoformat(),
                    "admin_unit_l1": farm.admin_unit_l1,
                    "admin_unit_l2": farm.admin_unit_l2,
                    "address_area": farm.address_area,
                    "municipality": farm.municipality,
                    "community": farm.community,
                    "locator_name": farm.locator_name,
                }
            }
            farms_data.append(farm_data)

        context["farms"] = json.dumps(farms_data)
        return context

    def get(self, request, *_args, **kwargs):
        """Shows the page with an empty form, or with the farm's form when the URL has its ID (404 if none exists)."""
        pk = self.kwargs.get('pk')
        # Determine if editing or creating a new Farm
        if pk:
            farm = get_object_or_404(Farm, pk=pk)
            # Pre-fill the form with the farm data and related address data if available
            initial_data = {
                'admin_unit_l1': farm.admin_unit_l1,
                'admin_unit_l2': farm.admin_unit_l2,
                'address_area': farm.address_area,
                'municipality': farm.municipality,
                'community': farm.community,
                'locator_name': farm.locator_name,
            }
            form = FarmForm(instance=farm, initial=initial_data)
        else:
            # Creating a new Farm
            form = FarmForm()

        context = self.get_context_data(**kwargs)
        context.update({
            'form': form,
            'is_edit': bool(pk)
        })
        return render(request, self.template_name, context)

    def post(self, request, *_args, **kwargs):
        """Adds or updates a farm from the form and redirects to the farms page with a success message.

        An invalid form shows the page again with an error message. A validation, database or other error shows the page
        with only an error message; database and unexpected errors are logged.
        """
        pk = self.kwargs.get('pk')
        org_farm_name = None
        try:
            if pk:
                # Update an existing Farm
                farm = get_object_or_404(Farm, pk=pk)
                org_farm_name = farm.name
                form = FarmForm(request.POST, instance=farm)
            else:
                # Create a new Farm
                form = FarmForm(request.POST)

            if form.is_valid():
                # Save the Farm
                farm_instance = form.save(commit=False)

                if pk:
                    farm_instance.lang_code = org_farm_name

                farm_instance.save()

                messages.success(request, "Farm saved successfully.")
                return redirect(self.success_url)
            else:
                messages.error(request, ERROR_PROCESSING)
                context = self.get_context_data(**kwargs)
                context['form'] = form
                context['is_edit'] = bool(pk)
                return render(request, self.template_name, context)
        except ValidationError as e:
            # Handle validation errors
            error_message = f"Validation Error: {str(e)}"
            return render(request, self.template_name, {'error': error_message})

        except (IntegrityError, DatabaseError):
            logger.exception("Saving a farm failed")
            error_message = "A database error occurred; nothing was saved. Please try again."
            return render(request, self.template_name, {'error': error_message})

        except Exception:
            logger.exception("Saving a farm failed")
            error_message = "An unexpected error occurred; nothing was saved. Please try again."
            return render(request, self.template_name, {'error': error_message})

    def delete(self, request, *_args, **kwargs):
        """Deletes the farm, and with it its parcels, from the database (not a soft delete); then go to the farms page.

        An error shows the page with only an error message; database and unexpected errors are logged.
        """
        # Handle DELETE requests to delete a Farm
        pk = kwargs.get('pk')
        try:
            farm = get_object_or_404(Farm, pk=pk)
            farm.delete()
            return redirect(self.success_url)

        except ObjectDoesNotExist as e:
            # Handle case where the Farm does not exist
            error_message = f"Error: {str(e)}"
            return render(request, self.template_name, {'error': error_message})

        except (IntegrityError, DatabaseError):
            logger.exception("Deleting farm %s failed", pk)
            error_message = "A database error occurred; the farm was not deleted. Please try again."
            return render(request, self.template_name, {'error': error_message})

        except Exception:
            logger.exception("Deleting farm %s failed", pk)
            error_message = "An unexpected error occurred; the farm was not deleted. Please try again."
            return render(request, self.template_name, {'error': error_message})
