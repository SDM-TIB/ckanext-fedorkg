# Changelog

# v0.12.0 - 2026-11-30
- Add configuration option `ckanext.fedorkg.llm.questions` to configure the example questions of the LLM-based question answering
  - Questions can be specified per language (languages of `ckan.locales_offered`); falls back to the default language
  - Button in the admin interface to suggest a translation of the questions using the configured LLM
- Fix last built-in example question exceeding the question length limit of the server; the limit is now 136 characters everywhere
- Add a button to the admin interface to reset the example questions to the defaults
- Add configuration option `ckanext.fedorkg.llm.max_question_length` to configure the maximum question length (default: 136)
- Update German translation

# v0.11.0 - 2026-07-02
- Add feature to set the LLM model via the admin interface
  - Validate model name against available models
- Add feature to set OpenAI API key via the admin interface 
- Hide LDMAsk if LLM model or OpenAI API key not set 
- Use `h.build_nav()` instead of custom helper for adding FedORKG to header
- Update German translation

# v0.10.1 - 2026-04-29
- Fix no `ckan.types` module in CKAN 2.9
- Update `DeTrusty` to `v0.24.0`

# v0.10.0 - 2026-02-27
- Update `DeTrusty` to `v0.23.0`
- Refactor authentication handling
- Improve passing of LLM and SPARQL URL
- Add DOM-ready guard
- Handle errors on LLM call
- Handle errors on query execution

# v0.9.1 - 2025-12-02
- Update `DeTrusty` to `v0.22.0`
- Change LLM from `o1-mini` to `o4-mini`

# v0.9.0 - 2025-08-13
- Update `DeTrusty` to `v0.21.2`
- Use `DeTrusty` for federation management
- Move adding/deleting knowledge graphs to background tasks
- Store status of background tasks in database
- Add table with status updates to the admin panel
- Add confirmation dialog for deleting knowledge graphs from the federation
- Serve a SPARQL endpoint containing the source descriptions
- Add CLI commands to initialize the database and start the SPARQL endpoint serving the source descriptions
- Update German translation

# v0.8.2 - 2025-04-09
- Fix URL for connecting to LLM

# v0.8.1 - 2025-02-05
- Update `DeTrusty` to `v0.19.1` to fix incompatibility issue with `python-dateutil`

# v0.8.0 - 2025-01-10
- Add feature triggering the translation of a question by clicking it

# v0.7.3 - 2024-12-10
- Update `DeTrusty` to `v0.19.0`

# v0.7.2 - 2024-11-29
- Rename admin interface template to avoid conflicts with other extensions

# v0.7.1 - 2024-11-27
- Add bottom margin for the 'ask' button
- Fix width of natural language question input field
- Fix the size of the DeTrusty icon in the footer
- Fix the marker for the LLM feature drop down for CKAN 2.9
- Update `DeTrusty` to `v0.18.3`
- Update German translation

# v0.7.0 - 2024-10-17
- Add federation management to the admin interface
- Update `DeTrusty` to `v0.18.2`
- Update German translation

# v0.6.1 - 2024-10-10
- Fix reading query timeout from config

# v0.6.0 - 2024-10-07
- Update `DeTrusty` to `v0.17.0`
- Add query timeout feature
  - Default is 60 seconds
  - Timeout is shown in the query interface
  - Timeout can be changed from the admin interface
- Update German translation

# v0.5.1 - 2024-10-07
- Fix footer alignment issue in different versions of CKAN

# v0.5.0 - 2024-10-02
- Include the logo of `DeTrusty` in the footer
- Add experimental feature `LLM-based Question Answering`

# v0.4.2 - 2024-07-29
- Update `DeTrusty` to `v0.16.1`

# v0.4.1 - 2024-07-23
- Update `DeTrusty` to `v0.16.0`
- Use `toolkit.c.user` instead of `common.current_user.name`
- Fix setting of default values for the default query and its name

# v0.4.0 - 2024-06-13
- Add feature to set the default query via the admin interface
- Verify default query
  - Syntactically using the parser of `DeTrusty`
  - Semantically by decomposing the query with `DeTrusty`
- Update German translation

# v0.3.3 - 2024-06-07
- Update `DeTrusty` to `v0.15.6`

# v0.3.2 - 2024-06-04
- Add bottom margin to SPARQL interface

# v0.3.1 - 2024-05-24
- Fix overwrite of some styles

# v0.3.0 - 2024-04-19
- Add dummy interface for removing knowledge graphs from the federation
- Add dummy interface for adding knowledge graphs to the federation
- Update German translation
- Add hyperlinks for the knowledge graphs of the federation in the admin page
- Update style of the table in the admin page
- Fix admin page causing FedORKG being marked as active tab

# v0.2.2 - 2024-04-12
- Update `DeTrusty` to `v0.15.4`
- Add footer

# v0.2.1 - 2024-04-10
- Choose admin tab icon based on CKAN version

# v0.2.0 - 2024-04-09
- Add first simple version of an admin interface
- Add internationalization support
- Add German translation
- Update `DeTrusty` to `v0.15.3`
- Fix `SetuptoolsDeprecationWarning`
  - The `namespace_packages` parameter is deprecated.
  - Replace its usage with implicit namespaces (PEP 420).

# v0.1.2 - 2024-04-08
- Fix breadcrumb URL for systems using a proxy

# v0.1.1 - 2024-03-13
- Fix navbar URL for systems using a proxy
- Use `toolkit.render()`
- Include `static` and `templates` as `package_data`

# v0.1.0 - 2024-02-14
- Prototype version