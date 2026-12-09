"""URN builders for the JSON-LD `@id` values (`urn:farmcalendar:<Class>:<id>`) and the OCSM_SCHEMA table."""


URN_BASE_NAMESPACE = 'urn:farmcalendar'

def generate_urn_prefix(*class_names):
    """Returns `urn:farmcalendar` followed by the given class names, joined with colons.

    It takes one sequence of names, e.g. ['Farm'] gives 'urn:farmcalendar:Farm'.
    """
    urn_prefix = ':'.join([URN_BASE_NAMESPACE] + list(*class_names))
    return urn_prefix

def generate_urn(*class_names, obj_id):
    """Returns the URN of an object: the prefix for the class names, a colon and `obj_id`.

    For example, the class name 'Farm' and the id 42 give 'urn:farmcalendar:Farm:42'.
    """
    urn_prefix = generate_urn_prefix(class_names)
    return f'{urn_prefix}:{obj_id}'


OCSM_SCHEMA = {}
