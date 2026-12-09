"""Web page views of the farm management app, gathered for urls.py."""

from .web_ui import *
from .farm_parcels import FarmParcelView as FarmParcelView
from .farms import FarmView as FarmView
from .provisory_ajax_handlers import AjaxHandlerView as AjaxHandlerView
from .farm_assets import *
from .farm_materials import *
from .reports import *
