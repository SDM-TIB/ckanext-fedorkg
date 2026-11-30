[![Latest Release](http://img.shields.io/github/release/SDM-TIB/ckanext-fedorkg.svg?logo=github)](https://github.com/SDM-TIB/ckanext-fedorkg/releases)
[![License: GPL v3](https://img.shields.io/github/license/SDM-TIB/ckanext-fedorkg?color=blue)](LICENSE.md)

[![CKAN](https://img.shields.io/badge/ckan-2.9%20%7C%202.10-orange.svg?style=flat)](https://github.com/ckan/ckan)

# FedORKG

`ckanext-fedorkg` is a CKAN plugin that adds support to query open research knowledge graphs via SPARQL queries.
FedORKG uses [DeTrusty](https://github.com/SDM-TIB/DeTrusty/) as federated query engine.
The visual query editor connecting the frontend and DeTrusty is implemented using the JavaScript library [YASGUI](https://github.com/TriplyDB/yasgui).

## LLM-based Question Answering

> [!NOTE]
> This feature is experimental.

Powered by a user-specified LLM, FedORKG is able to answer natural language questions over the federation by relying on the LLM to translate the question into a SPARQL query.
Check step 3 in the post-install setup as well as the configuration options `ckanext.fedorkg.llm.api_key` and `ckanext.fedorkg.llm.model` for how to configure this feature.
The example questions shown above the question input can be customized per language, either in the FedORKG admin interface (`/ckan-admin/fedorkg`) or via `ckanext.fedorkg.llm.questions`.

## Installation

Path variables used below:

- `$CKAN_STORAGE_PATH` (i.e., where CKAN stores files), e.g., `/var/lib/ckan`
- `$CKAN_INI` (i.e., the CKAN configuration file), e.g., `/etc/ckan/default/ckan.ini`

### Installing from Source

As usual for CKAN extensions, you can install `ckanext-fedorkg` as follows:

```bash
git clone git@github.com:SDM-TIB/ckanext-fedorkg.git
pip install -e ./ckanext-fedorkg
pip install -r ./ckanext-fedorkg/requirements.txt
```

### Post-install Setup

1. Copy your file for the source descriptions of DeTrusty to the following location:
   ```
   $CKAN_STORAGE_PATH/fedorkg/rdfmts.ttl
   ```
2. Add `fedorkg` to the list of plugins in your `$CKAN_INI`:
   ```ini
   ckan.plugins = ... fedorkg
   ```
   > [!NOTE]
   > If you have `ckanext-scheming` installed, you have to mention `fedorkg` before the scheming extension in your `$CKAN_INI`.
   > Otherwise the scheming extension overrides the changes of the FedORKG plugin.
3. Copy your file containing the instructions to be included in the prompt to the following location:
   ```
   $CKAN_STORAGE_PATH/fedorkg/prompt.txt
   ```
4. Make sure that the CKAN background job workers are running.
   Without them, the federation management features of FedORKG, i.e., adding and deleting knowledge graphs, will not work.
   - CKAN 2.9: https://docs.ckan.org/en/2.9/maintaining/background-tasks.html
   - CKAN 2.10: https://docs.ckan.org/en/2.10/maintaining/background-tasks.html
5. Initialize the database table for the FedORKG federation management news:
   ```bash
   ckan -c $CKAN_INI fedorkg initdb
   ```
6. Start the FedORKG source description SPARQL endpoint the background:
   ```bash
   ckan -c $CKAN_INI fedorkg start &> $CKAN_STORAGE_PATH/fedorkg/fedorkg-metadata.log &
   ```

## Configuration Options

- `ckanext.fedorkg.query` the default query shown to the users
  - Default: SELECT DISTINCT ?c WHERE { ?s a ?c }
- `ckanext.fedorkg.query.name` a human-readable name for the default query
  - Default: Covered Concepts 
- `ckanext.fedorkg.timeout` query execution timeout in seconds
  - Default: 60
- `ckanext.fedorkg.llm.api_key` OpenAI API key
  - Optional, if not provided, the NLP question answering feature cannot be used
  - May be passed alternatively as environment variable `OPENAI_API_KEY` (backwards compatibility)
- `ckanext.fedorkg.llm.model` OpenAI LLM model to use for translating NLP to SPARQL
  - Optional, if not provided, the NLP question answering feature cannot be used
- `ckanext.fedorkg.llm.max_question_length` maximum number of characters of a question for the natural language question answering
  - Default: 136
  - Allowed values: 1 to 1000; invalid values fall back to the default
  - Also applies to the example questions; example questions exceeding the limit cannot be asked
- `ckanext.fedorkg.llm.questions` example questions shown in the natural language question answering box
  - Optional, one of
    - a JSON object that maps language codes to lists of questions, e.g., `{"en": ["How many datasets are there?"], "de": ["Wie viele Datensätze gibt es?"]}`
    - a JSON list of strings or one question per line; the same questions are shown in all languages
  - The language codes are the ones of CKAN. Visitors see the questions of their language; if there are none, the ones of the default language (`ckan.locale_default`) and then the English ones are used. An empty list for a language means that no examples are shown for that language.
  - Each question may have at most `ckanext.fedorkg.llm.max_question_length` characters; at most 20 questions per language are allowed in the admin interface
  - If not set, a set of built-in (translated) example questions is shown; if set to an empty list (`[]`), no examples are shown
  - The admin interface offers one text field per language of `ckan.locales_offered`
    - The button "Suggest translation" translates the questions of the default language into another language using the configured LLM. Questions are sent to OpenAI for that. The suggestion is only filled into the text field and not saved until you click "Update", so you can review it. Text in double quotes is treated as a keyword and kept; the interface warns if a keyword changed or if a question became too long.
    - Questions of languages that are currently not offered are kept when saving but cannot be edited
    - The "Reset to defaults" button removes the customization of all languages; the built-in questions are shown again, even if a value is set in the CKAN configuration file
  - Example: `ckanext.fedorkg.llm.questions = {"en": ["How many datasets are there?"], "de": ["Wie viele Datensätze gibt es?"]}`

## Commands

`ckanext-fedorkg` offers the following commands, assuming `$CKAN_INI` is the path of your CKAN configuration file:

1. `initdb`: initializes the database table for the federation management news.
   ```bash
   ckan -c $CKAN_INI fedorkg initdb
   ```
2. `start`: starts the SPARQL endpoint serving the source description required for query decomposition and query planning.
   ```bash
   ckan -c $CKAN_INI fedorkg start
   ```
3. `version`: shows the current version of `ckanext-fedorkg` and DeTrusty.
   ```bash
   ckan -c $CKAN_INI fedorkg version
   ```

## Changelog

If you are interested in what has changed, check out the [changelog](CHANGELOG.md).

## License

`ckanext-fedorkg` is licensed under GPL-3.0, see the [license file](LICENSE).

## Development

The translations can be managed with the `Makefile`.
However, CKAN and its dependencies must be installed in the same environment for the commands to work.

## Publications

1. Philipp D. Rohde, Enrique Iglesias, Maria-Esther Vidal: _FedORKG: Accessing Federations of Open Research Knowledge Graphs_. In: 1. NFDI4Energy Conference. DOI [10.5281/zenodo.10591442](https://doi.org/10.5281/zenodo.10591442)
