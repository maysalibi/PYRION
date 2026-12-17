# PYRION
### Geospatial Wildfire Intelligence & Risk Prediction

**Understanding wildfire risk through satellite observations, meteorological intelligence, and machine learning.**

---

## Overview

PYRION is a geospatial environmental intelligence project designed to analyze wildfire activity, identify environmental conditions associated with fire outbreaks, and estimate wildfire risk across geographical regions.

By combining satellite-derived fire observations with meteorological and environmental data, PYRION aims to transform complex datasets into interpretable risk assessments that support environmental monitoring and early-warning decision-making.

The project explores the intersection of **Machine Learning, Geospatial Data Science, Remote Sensing, and Environmental Intelligence**.

## Objectives

- Analyze historical wildfire activity and geographical distribution.
- Integrate satellite fire observations with meteorological conditions.
- Identify environmental patterns associated with wildfire occurrence.
- Develop machine learning models to estimate regional wildfire risk.
- Visualize geographical risk patterns through interactive maps.
- Provide interpretable insights to support environmental risk assessment.

## Data Sources

PYRION is designed around publicly available scientific datasets.

| Source | Data | Purpose |
|---|---|---|
| NASA FIRMS | Active fire observations | Historical fire activity and spatial patterns |
| Copernicus ERA5 | Meteorological reanalysis | Temperature, wind, precipitation, humidity-related variables |

**NASA FIRMS:** https://firms.modaps.eosdis.nasa.gov/

**Copernicus Climate Data Store:** https://cds.climate.copernicus.eu/

## Methodology

The proposed analytical pipeline consists of several stages:

1. **Data Acquisition**  
   Retrieve satellite-derived fire observations and meteorological datasets.

2. **Data Processing**  
   Clean, transform, and organize datasets while handling missing values and inconsistencies.

3. **Geospatial Integration**  
   Align fire observations with geographical coordinates, time intervals, and corresponding weather conditions.

4. **Feature Engineering**  
   Extract relevant environmental variables and identify patterns associated with wildfire activity.

5. **Predictive Modeling**  
   Investigate machine learning approaches for wildfire risk estimation and classification.

6. **Geospatial Visualization**  
   Present geographical patterns and estimated risk levels through interactive visualizations.

## Machine Learning Approach

Potential models to investigate include:

- Logistic Regression
- Random Forest
- XGBoost
- Support Vector Machines

Model selection and evaluation will consider:

- Precision and Recall
- F1-Score
- ROC-AUC
- Confusion Matrix
- Spatial and temporal generalization

The objective is not simply to maximize predictive accuracy, but to develop a model whose predictions can be interpreted and evaluated in an environmental context.

## Planned Technology Stack

| Area | Technologies |
|---|---|
| Programming | Python |
| Data Analysis | Pandas, NumPy |
| Machine Learning | Scikit-learn, XGBoost |
| Geospatial Processing | GeoPandas, Rasterio |
| Visualization | Folium, Plotly |
| Backend | FastAPI |
| Database | PostgreSQL / PostGIS |
| Development | Jupyter Notebook, Git |

*The final technology selection will depend on the implementation requirements.*

## Project Scope

The initial geographical study may focus on Tunisia, with the possibility of extending the analysis to other regions as data availability and model generalization allow.

PYRION is intended as a research and development project exploring the use of data-driven methods for environmental risk intelligence.

## Current Development Status

**Status: In Development**

The project is being developed progressively, beginning with data acquisition, preprocessing, and exploratory geospatial analysis, followed by predictive modeling and visualization.

Planned development milestones:

- [ ] NASA FIRMS data acquisition
- [ ] ERA5 meteorological data integration
- [ ] Data cleaning and preprocessing
- [ ] Exploratory data analysis
- [ ] Geospatial feature engineering
- [ ] Wildfire risk modeling
- [ ] Model evaluation and interpretation
- [ ] Interactive geospatial dashboard
- [ ] Risk assessment and reporting

## Scientific Considerations

Wildfire occurrence is influenced by multiple interacting factors, including vegetation, land characteristics, human activity, and meteorological conditions.

PYRION explores selected environmental indicators and their relationship with wildfire activity. Its predictions should be understood as experimental risk estimates, not definitive forecasts or replacements for official emergency-warning systems.

## Author

**Mays Alibi**

Software Engineering & Information Systems Student  
Interested in Machine Learning, Intelligent Systems, Geospatial Data Science, and Cybersecurity.

- GitHub: https://github.com/maysalibi
- LinkedIn: https://www.linkedin.com/in/mays-alibi

---

*PYRION — Turning environmental data into actionable intelligence.*
