# Verification record

The upgraded project was executed locally using Python 3.12.16, NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, and Matplotlib 3.10.8.

- 19 core unit/integration tests passed.
- 1 Streamlit smoke test was skipped because Streamlit could not be installed in the restricted build environment (package download timed out). Python compilation succeeded for the dashboard; live rendering and interactions still require verification after dependency installation.
- Ran the complete synthetic 2015–2024 demo across four holding periods, including the sensitivity grid and static PNG exports.
- Ran the no-drift synthetic control experiment. The 20-day strategy returned -25.69% cumulatively under the default cost and risk assumptions, compared with +76.65% in the deliberately drift-injected scenario. Neither is real-market evidence.
- Ran the historical CSV ingestion path with fictional test prices, earnings, benchmark and membership files, producing two strategy reports.
- Inspected the generated portfolio chart.
- GitHub Actions configuration is included; the remote workflow has not been run and the GitHub repository has not been modified.
