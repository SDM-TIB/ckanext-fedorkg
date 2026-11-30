
import functools
import json
import os

import ckan.lib.base as base
import ckan.logic as logic
import ckan.model as model
import ckan.plugins.toolkit as toolkit
import requests
from ckan.common import config

LLM_API_KEY_KEY = 'ckanext.fedorkg.llm.api_key'
LLM_QUESTIONS_KEY = 'ckanext.fedorkg.llm.questions'
LLM_MAX_QUESTION_LENGTH_KEY = 'ckanext.fedorkg.llm.max_question_length'
DEFAULT_MAX_QUESTION_LENGTH = 136
MIN_MAX_QUESTION_LENGTH = 1
MAX_MAX_QUESTION_LENGTH = 1000  # sanity bound; every character is sent to the LLM
LLM_MAX_QUESTIONS = 20


def icon():
    if toolkit.check_ckan_version(min_version='2.10'):
        return 'magnifying-glass'
    else:
        return 'search'


def require_access(action_name):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            context = {
                'model': model,
                'session': model.Session,
                'user': toolkit.c.user,
                'auth_user_obj': toolkit.c.userobj
            }
            try:
                toolkit.check_access(action_name, context)
            except logic.NotAuthorized:
                base.abort(403, toolkit._('Need to be system administrator to administer.'))
            return fn(*args, **kwargs)
        return wrapper
    return deco


def get_api_key():
    return config.get(LLM_API_KEY_KEY, os.environ.get('OPENAI_API_KEY', ''))


def validate_model_name(model_name, api_key=get_api_key()):
    url = "https://api.openai.com/v1/models"
    headers = {"Authorization": f"Bearer {api_key}"}

    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            models = [model_['id'] for model_ in response.json()['data']]
            return model_name in models
        return False
    except:
        return False


def get_max_question_length():
    """Maximum length of a question for the LDMAsk feature.

    Single source of truth for the input's maxlength, the admin validation, and views.llm().
    Falls back to the default if the option is unset or not a valid value.
    """
    try:
        value = int(config.get(LLM_MAX_QUESTION_LENGTH_KEY, DEFAULT_MAX_QUESTION_LENGTH))
    except (TypeError, ValueError):
        return DEFAULT_MAX_QUESTION_LENGTH
    if value < MIN_MAX_QUESTION_LENGTH or value > MAX_MAX_QUESTION_LENGTH:
        return DEFAULT_MAX_QUESTION_LENGTH
    return value


def default_example_questions():
    """Example questions shown if the administrator has not configured any.
    They are translated at call time."""
    _ = toolkit._
    return [
        _('What are the datasets that contain the keyword "cancer" in the description of the dataset?'),
        _('What is the frequency of the datasets per data format?'),
        _('What is the frequency of the datasets per organization?'),
        _('What are the resources that include the word "metadata" in the description of the resource?'),
        _('What are title, year, and research field label of the papers that describe a dataset?'),
        _('What is the title of the datasets that are described by papers, also provide title, year, and research field label of these papers?'),
    ]


def parse_example_questions(raw):
    """Parse the stored value of the example questions.

    Accepts a JSON list of strings (as written by the admin interface) or a
    plain newline-separated string (convenient in ckan.ini).
    Returns a cleaned list: stripped, no blanks, no duplicates, order kept.
    """
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        items = raw
    else:
        raw = str(raw).strip()
        try:
            items = json.loads(raw)
            if not isinstance(items, list):
                raise ValueError
        except ValueError:
            items = raw.replace('\\n', '\n').splitlines()

    questions = []
    for item in items:
        item = str(item).strip()
        if item and item not in questions:
            questions.append(item)
    return questions


def get_example_questions():
    """Example questions for the LDMAsk box.

    Not configured -> built-in defaults. Configured as an empty list -> no examples.
    """
    raw = config.get(LLM_QUESTIONS_KEY, None)
    if raw is None or (isinstance(raw, str) and raw.strip() == ''):
        return default_example_questions()
    return parse_example_questions(raw)
