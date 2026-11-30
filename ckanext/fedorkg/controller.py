import json
import logging
from urllib.parse import unquote
from uuid import uuid4

import ckan.lib.helpers as h
import ckan.logic as logic
from DeTrusty.Decomposer import Decomposer
from DeTrusty.Molecule.MTCreation import Endpoint, _accessible_endpoints
from ckan.common import request, config
from ckan.plugins import toolkit
from flask import jsonify
from ckanext.fedorkg.helpers import (
    require_access, validate_model_name, LLM_API_KEY_KEY, get_api_key,
    LLM_QUESTIONS_KEY, LLM_MAX_QUESTION_LENGTH_KEY, LLM_MAX_QUESTIONS,
    MIN_MAX_QUESTION_LENGTH, MAX_MAX_QUESTION_LENGTH, get_max_question_length,
    get_all_example_questions, get_editable_example_questions, get_offered_locales, load_example_questions,
    parse_example_questions, translate_questions, check_translation
)
from ckanext.fedorkg.metadata import SEMSD_PATH, MetadataConfig
from ckanext.fedorkg.model.crud import NewsQuery

DEFAULT_QUERY_KEY = 'ckanext.fedorkg.query'
DEFAULT_QUERY_NAME_KEY = 'ckanext.fedorkg.query.name'
QUERY_TIMEOUT_KEY = 'ckanext.fedorkg.timeout'
LLM_MODEL_KEY = 'ckanext.fedorkg.llm.model'

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
logger.addHandler(logging.StreamHandler())


class FedORKGController:

    @staticmethod
    @require_access('fedorkg_admin')
    def delete_kg(kg):
        kg = unquote(kg)
        toolkit.enqueue_job(delete_kg_from_federation, [kg], title=f'Deleting {kg} from federation')
        toolkit.h.flash_notice(toolkit._('Your request has been added to the job queue. Check the FedORKG news feed for updates on the task.'))
        return h.helper_functions.redirect_to(h.url_for('fedorkg_admin.admin'))

    @staticmethod
    @require_access('fedorkg_admin')
    def add_kg():
        kg = request.form.get('kg')
        toolkit.enqueue_job(add_kg_to_federation, [kg], title=f'Adding {kg} to federation')
        toolkit.h.flash_notice(toolkit._('Your request has been added to the job queue. Check the FedORKG news feed for updates on the task.'))
        return h.helper_functions.redirect_to(h.url_for('fedorkg_admin.admin'))

    @staticmethod
    @require_access('fedorkg_admin')
    def translate_example_questions():
        """Suggest a translation of example questions; nothing is saved."""
        payload = request.get_json(silent=True) or {}
        locales = {locale['code']: locale for locale in get_offered_locales()}
        source = locales.get(payload.get('source_lang'))
        target = locales.get(payload.get('target_lang'))
        if source is None or target is None or source is target:
            return jsonify({'error': toolkit._('Invalid source or target language.')}), 400

        questions = parse_example_questions(payload.get('questions'))
        if len(questions) == 0:
            return jsonify({'error': toolkit._('There are no questions to translate.')}), 400
        if len(questions) > LLM_MAX_QUESTIONS:
            return jsonify({'error': toolkit._('You can specify at most {max_questions} example questions.').format(
                max_questions=LLM_MAX_QUESTIONS
            )}), 400

        api_key = get_api_key()
        model = config.get(LLM_MODEL_KEY, '')
        if api_key == '' or model == '':
            return jsonify({'error': toolkit._('Missing OpenAI API key or LLM model. Please, set them in the LDMAsk section.')}), 400

        try:
            translated = translate_questions(questions, source['name'], target['name'], api_key, model)
        except ValueError:
            return jsonify({'error': toolkit._('The LLM returned an unexpected response. Please, try again.')}), 502
        except Exception as err:
            logger.warning('Translating the example questions failed: %s', err)
            return jsonify({'error': toolkit._('The translation failed. Please, try again.')}), 502

        return jsonify({
            'questions': translated,
            'warnings': check_translation(questions, translated, get_max_question_length())
        })

    @staticmethod
    @require_access('fedorkg_admin')
    def reset_llm_questions():
        # An empty value means "not customized", i.e., the built-in default questions are used.
        # Writing the empty value (instead of deleting the entry) makes sure that the change is
        # picked up by all CKAN workers and takes precedence over a value set in the CKAN config file.
        logic.get_action(u'config_option_update')({
            u'user': toolkit.c.user
        }, {
            LLM_QUESTIONS_KEY: ''
        })
        toolkit.h.flash_success(toolkit._('The example questions have been reset to the defaults.'))
        return h.helper_functions.redirect_to(h.url_for('fedorkg_admin.admin'))

    @staticmethod
    @require_access('fedorkg_admin')
    def admin():
        error = False
        if request.method == 'POST':
            action = request.form.get('action', None)
            if action == 'default_query':
                query = request.form.get(DEFAULT_QUERY_KEY, '').strip().replace('\r\n', '\n')
                query_name = request.form.get(DEFAULT_QUERY_NAME_KEY, '').strip()
                if query != '' and query_name != '':
                    decomposed_query = None
                    try:
                        decomposed_query = Decomposer(query, MetadataConfig()).decompose()
                    except:
                        error = True
                        toolkit.h.flash_error(toolkit._('The query is malformed. Please, check your syntax.'))

                    if not error:
                        if decomposed_query is None:
                            toolkit.h.flash_error(toolkit._('The query cannot be answer by the federation of FedORKG.'))
                        else:
                            logic.get_action(u'config_option_update')({
                                u'user': toolkit.c.user
                            }, {
                                DEFAULT_QUERY_KEY: query.replace('\n', '\\n'),
                                DEFAULT_QUERY_NAME_KEY: query_name
                            })
                            toolkit.h.flash_success(toolkit._('The default query has been updated successfully.'))
                else:
                    toolkit.h.flash_error(toolkit._('The default query and its name are required.'))
            elif action == 'query_timeout':
                timeout = request.form.get(QUERY_TIMEOUT_KEY, '')
                try:
                    timeout = int(timeout)
                except ValueError:
                    error = True
                    toolkit.h.flash_error(toolkit._('The query timeout is specified in full seconds. Please, provide input that can be parsed as an integer.'))

                if not error:
                    logic.get_action(u'config_option_update')({
                        u'user': toolkit.c.user
                    }, {
                        QUERY_TIMEOUT_KEY: timeout
                    })
                    toolkit.h.flash_success(toolkit._('New query timeout set successfully.'))
            elif action == 'llm':
                llm_api_key = request.form.get(LLM_API_KEY_KEY, '')
                if not llm_api_key:
                    error = True
                    toolkit.h.flash_error(toolkit._('You need to provide an OpenAI API key.'))

                llm_model = request.form.get(LLM_MODEL_KEY, '')
                if not error and (not llm_model or not validate_model_name(llm_model, llm_api_key)):
                    error = True
                    all_models_url = 'https://developers.openai.com/api/docs/models/all'
                    toolkit.h.flash_error(h.literal(toolkit._('You need to provide a valid LLM model name. Check the available models here:') + f' <a href="{all_models_url}" target="_blank">{all_models_url}</a>'))

                if not error:
                    logic.get_action(u'config_option_update')({
                        u'user': toolkit.c.user
                    }, {
                        LLM_MODEL_KEY: llm_model,
                        LLM_API_KEY_KEY: llm_api_key
                    })
                    toolkit.h.flash_success(toolkit._('New LLM configuration set successfully.'))
            elif action == 'llm_questions':
                locales = get_offered_locales()
                existing = load_example_questions()
                max_length = get_max_question_length()
                # keep the questions of languages that are currently not offered; they cannot be edited here
                offered = {locale['code'] for locale in locales}
                stored = {code: questions for code, questions in existing.items() if code not in offered} \
                    if isinstance(existing, dict) else {}

                for locale in locales:
                    questions = parse_example_questions(
                        request.form.get(f'{LLM_QUESTIONS_KEY}.{locale["code"]}', '').replace('\r\n', '\n')
                    )
                    too_long = [q for q in questions if len(q) > max_length]
                    if too_long:
                        error = True
                        toolkit.h.flash_error('{}: {}'.format(locale['label'], toolkit._('Questions can have at most {max_length} characters. The following question is too long: {question}').format(
                            max_length = max_length,
                            question = too_long[0]
                        )))
                    elif len(questions) > LLM_MAX_QUESTIONS:
                        error = True
                        toolkit.h.flash_error('{}: {}'.format(locale['label'], toolkit._('You can specify at most {max_questions} example questions.').format(
                            max_questions = LLM_MAX_QUESTIONS
                        )))
                    elif questions:
                        stored[locale['code']] = questions

                if not error:
                    logic.get_action(u'config_option_update')({
                        u'user': toolkit.c.user
                    }, {
                        LLM_QUESTIONS_KEY: json.dumps(stored, ensure_ascii=False) if stored else '[]'  # no questions at all: no examples are shown
                    })
                    toolkit.h.flash_success(toolkit._('The example questions have been updated successfully.'))
            elif action == 'llm_max_question_length':
                try:
                    max_length = int(request.form.get(LLM_MAX_QUESTION_LENGTH_KEY, ''))
                    if not MIN_MAX_QUESTION_LENGTH <= max_length <= MAX_MAX_QUESTION_LENGTH:
                        raise ValueError
                except ValueError:
                    error = True
                    toolkit.h.flash_error(toolkit._('The maximum question length must be a whole number between {min_value} and {max_value}.').format(
                        min_value = MIN_MAX_QUESTION_LENGTH,
                        max_value = MAX_MAX_QUESTION_LENGTH
                    ))

                if not error:
                    logic.get_action(u'config_option_update')({
                        u'user': toolkit.c.user
                    }, {
                        LLM_MAX_QUESTION_LENGTH_KEY: max_length
                    })
                    toolkit.h.flash_success(toolkit._('The maximum question length has been set successfully.'))
                    # the example questions are clickable, so too long ones would be rejected by the server
                    too_long = [q for q in get_all_example_questions() if len(q) > max_length]
                    if too_long:
                        toolkit.h.flash_notice(toolkit._('{count} example question(s) exceed the new limit and cannot be asked. Please, shorten or remove them.').format(
                            count = len(too_long)
                        ))
            elif action == 'delete_news':
                news_id = request.form.get('news_id', None)
                if news_id is not None:
                    NewsQuery.delete_news(news_id)

        return toolkit.render('admin_fedorkg.jinja2',
                              extra_vars={
                                  'query': config.get(DEFAULT_QUERY_KEY).strip().replace('\\n', '\n'),
                                  'query_name': config.get(DEFAULT_QUERY_NAME_KEY).strip().replace('\\n', '\n'),
                                  'timeout': config.get(QUERY_TIMEOUT_KEY),
                                  'llm_model': config.get(LLM_MODEL_KEY),
                                  'llm_api_key': get_api_key(),
                                  'llm_locales': [
                                      dict(locale, questions='\n'.join(get_editable_example_questions(locale['code'])))
                                      for locale in get_offered_locales()
                                  ],
                                  'llm_translation_available': get_api_key() != '' and config.get(LLM_MODEL_KEY, '') != '',
                                  'llm_max_questions': LLM_MAX_QUESTIONS,
                                  'llm_max_question_length': get_max_question_length(),
                                  'llm_max_question_length_min': MIN_MAX_QUESTION_LENGTH,
                                  'llm_max_question_length_max': MAX_MAX_QUESTION_LENGTH,
                                  'kgs': sorted(list(MetadataConfig().getEndpoints().keys())),
                                  'fedorkg_news': NewsQuery.read_all_news()
                              })


def add_kg_to_federation(kg):
    NewsQuery.create(uuid4(), kg, 'notice', toolkit._('Starting to add the knowledge graph.'))
    error = False
    msg = toolkit._('Added the knowledge graph successfully.')
    endpoint = Endpoint(kg)
    accessible = endpoint in _accessible_endpoints([endpoint])
    if accessible:
        try:
            metadata = MetadataConfig()
            metadata.add_endpoint(kg)
            metadata.saveToFile(SEMSD_PATH)
        except Exception as e:
            error = True
            logger.exception(e)
            msg = toolkit._('Exception while adding! {exc_type} {exc_args}').format(
                exc_type=type(e).__name__,
                exc_args=e.args
            )
    else:
        error = True
        msg = toolkit._('The knowledge graph is not accessible and, hence, cannot be added to the federation.')

    NewsQuery.create(uuid4(), kg, 'error' if error else 'success', msg)


def delete_kg_from_federation(kg):
    NewsQuery.create(uuid4(), kg, 'notice', toolkit._('Starting to delete the knowledge graph.'))
    error = False
    msg = toolkit._('Removed the knowledge graph successfully.')
    try:
        metadata = MetadataConfig()
        metadata.delete_endpoint(kg)
        metadata.saveToFile(SEMSD_PATH)
    except Exception as e:
        error = True
        logger.exception(e)
        msg = toolkit._('Exception while removing! {exc_type} {exc_args}').format(
            exc_type=type(e).__name__,
            exc_args=e.args
        )

    NewsQuery.create(uuid4(), kg, 'error' if error else 'success', msg)
