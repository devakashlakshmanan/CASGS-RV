
import sys
import numpy
import scipy
import pandas
import matplotlib
import control
import sklearn
import streamlit

print("=" * 50)
print("CASGS-RV POC - Environment Verification")
print("=" * 50)

print("Python       :", sys.version.split()[0])
print("NumPy        :", numpy.__version__)
print("SciPy        :", scipy.__version__)
print("Pandas       :", pandas.__version__)
print("Matplotlib   :", matplotlib.__version__)
print("Control      :", control.__version__)
print("Scikit-learn :", sklearn.__version__)
print("Streamlit    :", streamlit.__version__)

print("=" * 50)
print("All required libraries imported successfully!")
print("CASGS-RV development environment is ready.")
print("=" * 50)
