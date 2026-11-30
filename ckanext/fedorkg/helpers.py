
import functools
import json
import os
import re

import ckan.lib.base as base
import ckan.logic as logic
import ckan.model as model
import ckan.plugins.toolkit as toolkit
import requests
from babel.support import Translations
from ckan.common import config

LLM_API_KEY_KEY = 'ckanext.fedorkg.llm.api_key'
LLM_QUESTIONS_KEY = 'ckanext.fedorkg.llm.questions'
LLM_MAX_QUESTION_LENGTH_KEY = 'ckanext.fedorkg.llm.max_question_length'
DEFAULT_MAX_QUESTION_LENGTH = 136
MIN_MAX_QUESTION_LENGTH = 1
MAX_MAX_QUESTION_LENGTH = 1000  # sanity bound; every character is sent to the LLM
LLM_MAX_QUESTIONS = 20
I18N_PATH = os.path.join(os.path.dirname(__file__), 'i18n')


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


def default_example_questions(lang=None):
    """Example questions shown if the administrator has not configured any.

    They are translated into the language of the current request or, if given, into `lang`.
    """
    if lang is None:
        _ = toolkit._
    else:
        _ = Translations.load(I18N_PATH, [lang], 'ckanext-fedorkg').gettext
    return [
        _('What are the datasets that contain the keyword "cancer" in the description of the dataset?'),
        _('What is the frequency of the datasets per data format?'),
        _('What is the frequency of the datasets per organization?'),
        _('What are the resources that include the word "metadata" in the description of the resource?'),
        _('What are title, year, and research field label of the papers that describe a dataset?'),
        _('What is the title of the datasets that are described by papers, also provide title, year, and research field label of these papers?'),
    ]


def get_default_locale():
    return config.get('ckan.locale_default') or 'en'


def get_offered_locales():
    """The languages offered by this CKAN instance (`ckan.locales_offered`), the default language first.

    Returns a list of dicts with the keys `code` (e.g., `pt_BR`), `name` (English name, e.g., German),
    `label` (English and native name, e.g., German (Deutsch)), and `is_default`.
    """
    default = get_default_locale()
    locales = []
    for locale in toolkit.h.get_available_locales():
        code = getattr(locale, 'short_name', None) or str(locale)
        english = locale.get_display_name('en') or code
        native = locale.get_display_name(locale) or english
        label = english if native.lower() == english.lower() else f'{english} ({native})'
        locales.append({'code': code, 'name': english, 'label': label, 'is_default': code == default})
    locales.sort(key=lambda loc: not loc['is_default'])  # stable: default first, order of CKAN kept
    import logging
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.DEBUG)
    logger.error('Available locales: ' + str(locales))
    return locales


def _clean_questions(items):
    """Stripped, no blanks, no duplicates, order kept."""
    questions = []
    for item in items:
        item = str(item).strip()
        if item and item not in questions:
            questions.append(item)
    return questions


def parse_example_questions(raw):
    """Parse a list of example questions.

    Accepts a list, a JSON list of strings, or a plain newline-separated string
    (what the admin interface and ckan.ini offer).
    Returns a cleaned list: stripped, no blanks, no duplicates, order kept.
    """
    if raw is None:
        return []
    if isinstance(raw, (list, tuple)):
        return _clean_questions(raw)

    raw = str(raw).strip()
    try:
        items = json.loads(raw)
        if not isinstance(items, list):
            raise ValueError
    except ValueError:
        items = raw.replace('\\n', '\n').splitlines()
    return _clean_questions(items)


def load_example_questions():
    """The configured example questions, as they are stored.

    Returns None if not configured (-> built-in defaults), a list (-> same questions for all languages),
    or a dict mapping language codes to lists of questions (-> per language).
    """
    raw = config.get(LLM_QUESTIONS_KEY, None)
    if raw is None:
        return None
    if isinstance(raw, str):
        raw = raw.strip()
        if raw == '':
            return None
        try:
            raw = json.loads(raw)
        except ValueError:
            pass  # plain text, one question per line

    if isinstance(raw, dict):
        return {
            str(code): parse_example_questions(questions)
            for code, questions in raw.items()
            if isinstance(questions, (str, list, tuple))
        }
    return parse_example_questions(raw)


def get_example_questions(lang=None):
    """Example questions for the LDMAsk box in the language `lang` (default: default language).

    Not configured -> built-in defaults (translated).
    List -> the same questions for all languages.
    Dict -> questions of the first match of: `lang`, its base language (pt_BR -> pt), the default language,
    English; no match -> built-in defaults. A language with an empty list explicitly has no examples.
    """
    data = load_example_questions()
    if data is None:
        return default_example_questions()
    if isinstance(data, list):
        return data

    candidates = []
    for code in (lang, (lang or '').split('_')[0], get_default_locale(), 'en'):
        if code and code not in candidates:
            candidates.append(code)
    for code in candidates:
        if code in data:
            return data[code]
    return default_example_questions()


def get_all_example_questions():
    """All configured example questions of all languages."""
    data = load_example_questions()
    if data is None:
        return default_example_questions()
    if isinstance(data, list):
        return data
    return [question for questions in data.values() for question in questions]


def get_editable_example_questions(code):
    """The questions to show in the admin interface for the language `code`.

    An empty list means that the language has no questions of its own, i.e., the default language's are used.
    """
    data = load_example_questions()
    default = get_default_locale()
    if data is None:
        questions = default_example_questions(code)
        if code != default and questions == default_example_questions(default):
            return []  # not translated, the default language's questions would be shown anyway
        return questions
    if isinstance(data, list):
        return data if code == default else []
    return data.get(code, [])


def translate_questions(questions, source_language, target_language, api_key, model):
    """Translate example questions with the LLM; the result is only a suggestion and needs a review.

    Raises requests exceptions if the request fails and ValueError if the response is not usable.
    """
    prompt = (
        'You translate example questions of a natural language interface to a federation of research knowledge '
        'graphs. The knowledge graphs describe datasets, resources, organizations, and scientific papers.\n'
        f'Translate each of the following questions from {source_language} to {target_language}.\n'
        'Rules:\n'
        '- Text enclosed in double quotes is a literal keyword that is matched against the data. '
        'Keep it exactly as it is, including the straight double quotes (").\n'
        '- Translate everything else into natural phrasing that a native speaker would use.\n'
        '- Keep the order and the number of the questions.\n'
        '- Respond only with a JSON array of strings, without any explanation and without Markdown.\n'
        f'Questions: {json.dumps(questions, ensure_ascii=False)}'
    )
    response = requests.post(
        'https://api.openai.com/v1/chat/completions',
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'},
        json = {'model': model, 'messages': [{'role': 'user', 'content': prompt}]},
        timeout = 120
    )
    response.raise_for_status()
    content = response.json()['choices'][0]['message']['content'].strip()
    content = re.sub(r'^```(?:json)?\s*|\s*```$', '', content).strip()  # in case of Markdown fences anyway
    translated = json.loads(content)
    if not isinstance(translated, list) or len(translated) != len(questions) \
            or not all(isinstance(question, str) for question in translated):
        raise ValueError('The LLM did not return exactly one translation per question.')
    return [question.strip() for question in translated]


def check_translation(source_questions, translated_questions, max_length):
    """Find the (1-based) lines of a translation that probably need attention.

    `keywords`: a keyword in double quotes of the source is missing in the translation.
    `too_long`: the translation exceeds the maximum question length.
    """
    keywords, too_long = [], []
    for number, (source, translated) in enumerate(zip(source_questions, translated_questions), start=1):
        if any(keyword not in translated for keyword in re.findall(r'"([^"]+)"', source)):
            keywords.append(number)
        if len(translated) > max_length:
                too_long.append(number)
    return {'keywords': keywords, 'too_long': too_long}
