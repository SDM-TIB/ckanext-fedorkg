
import os

import requests
from DeTrusty import __version__ as detrusty_version
from DeTrusty import run_query
from ckan.common import request, config
from ckan.plugins import toolkit
from ckanext.fedorkg import __version__ as fedorkg_version
from ckanext.fedorkg.controller import FedORKGController, DEFAULT_QUERY_KEY, DEFAULT_QUERY_NAME_KEY, QUERY_TIMEOUT_KEY, LLM_MODEL_KEY
from ckanext.fedorkg.helpers import get_api_key, get_example_questions, get_max_question_length
from ckanext.fedorkg.metadata import FEDORKG_PATH, MetadataConfig
from flask import Blueprint, jsonify, request

fedorkg = Blueprint('fedorkg', __name__, url_prefix='/fedorkg')
admin_bp = Blueprint('fedorkg_admin', __name__ + '_admin', url_prefix='/ckan-admin')


def init_prompt():
    with open(os.path.join(FEDORKG_PATH, 'prompt.txt'), 'r', encoding='utf-8') as prompt_file:
        return prompt_file.read()


prompt = init_prompt()


def query_editor():
    if toolkit.check_ckan_version(min_version='2.10'):
        margin = '-0.75rem'
    else:
        margin = '-15px'
    return toolkit.render('sparql.jinja2',
                          extra_vars={
                              'detrusty_version': detrusty_version,
                              'fedorkg_version': fedorkg_version,
                              'default_query': config.get(DEFAULT_QUERY_KEY, ''),
                              'default_query_name': config.get(DEFAULT_QUERY_NAME_KEY, ''),
                              'margin': margin,
                              'timeout': config.get(QUERY_TIMEOUT_KEY),
                              'llm_url': toolkit.url_for('fedorkg.llm'),
                              'llm_model': config.get(LLM_MODEL_KEY, ''),
                              'llm_api_key_set': len(get_api_key()) > 0,
                              'llm_questions': get_example_questions(toolkit.h.lang()),
                              'llm_max_question_length': get_max_question_length,
                              'sparql_url': toolkit.url_for('fedorkg.sparql'),
                          })


def sparql():
    query = request.values.get('query', None)
    if query is None:
        return jsonify({"result": [], "error": "No query passed."})
    yasqe = request.values.get('yasqe', False)
    return jsonify(
        run_query(
            query=query,
            config=MetadataConfig(),
            join_stars_locally=False,
            yasqe=yasqe,
            timeout=int(config.get(QUERY_TIMEOUT_KEY))
        )
    )


def llm():
    question = request.values.get('question', None)
    if question is None:
        return jsonify({'error': 'No question passed.'}), 400
    elif len(question) > get_max_question_length():
        return jsonify({'error': f'Your question exceeds {get_max_question_length()} characters.'}), 400
    else:
        api_key = get_api_key()
        if api_key == '':
            return jsonify({'error': 'Missing OpenAI API key.'}), 401

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}'
        }
        data = {
            "model": config.get(LLM_MODEL_KEY, ""),
            "messages": [
                {"role": "user", "content": f"{prompt}\n{question}"}
            ]
        }

        try:
            response = requests.post('https://api.openai.com/v1/chat/completions', headers=headers, json=data)
            response.raise_for_status()  # Raise an error for bad status codes
            content = response.json()['choices'][0]['message']['content']
            return content
        except requests.exceptions.HTTPError as http_err:
            return jsonify({'error': f'HTTP error occurred: {http_err}'}), 502
        except Exception as err:
            return jsonify({'error': f'An error occurred: {err}'}), 500


fedorkg.add_url_rule('/sparql', view_func=query_editor, methods=['GET'])
fedorkg.add_url_rule('/sparql', view_func=sparql, methods=['POST'])
fedorkg.add_url_rule('/llm', view_func=llm, methods=['POST'])
admin_bp.add_url_rule('/fedorkg', view_func=FedORKGController.admin, methods=['GET', 'POST'])
admin_bp.add_url_rule('/fedorkg/delete_kg/<kg>', view_func=FedORKGController.delete_kg, methods=['POST'])
admin_bp.add_url_rule('/fedorkg/add_kg', view_func=FedORKGController.add_kg, methods=['POST'])
admin_bp.add_url_rule('/fedorkg/translate_example_questions', view_func=FedORKGController.translate_example_questions, methods=['POST'])
admin_bp.add_url_rule('/fedorkg/reset_llm_questions', view_func=FedORKGController.reset_llm_questions, methods=['POST'])


def get_blueprints():
    return [fedorkg, admin_bp]
