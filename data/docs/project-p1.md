---
id: CUR-P1
title: "Project 1: Neural Network Families"
doc_type: curriculum
category: project_spec
week: 8
effective_date: 2026-11-16
source: https://2494-gen-ai-cn.github.io/training/projects/P1-neural-network-families.html
---

# Project 1: Neural Network Families

Weeks 6–8. Individual. Showcase: Week 8 Day 5 — Fri Dec 4, 2026. Hand-in folder: `projects/P1/` in your learner repository.

## Summary
Working alone, pick a real dataset and take it through the whole machine learning workflow with a neural network built in TensorFlow / Keras: problem, dataset, preprocessing, model, training, evaluation, improvement, presentation.

## Options
- Tabular classification or regression with a Dense network (accuracy, precision, recall, F1, confusion matrix; or MSE, MAE and a predicted-against-actual plot).
- Image classification with a Dense network or a CNN (accuracy, confusion matrix, misclassified images).
- Autoencoder for denoising or anomalies (reconstructions, reconstruction error, threshold choice).
- Text classification with TF-IDF features into a Dense network (stretch: TextVectorization and Embedding layers).

## Dataset rules
- Loads in Colab from code with no manual upload; small enough to train in minutes on CPU; not a dataset the course notebooks already used (no MNIST digits, no breast cancer set, no 8 by 8 digits).

## Build
One notebook that runs top to bottom: problem statement, dataset, preprocessing, model with reasons, training curves, evaluation with error analysis, one improvement attempt measured before and after, limitations and next steps.

## Rules
- TensorFlow / Keras in Google Colab on CPU. Hold out a test set and use it once at the end. Set random seeds. The work is your own.

## Presentation
- Fri Dec 4, 2026, on the call; 5 to 7 minutes each including questions; slide deck with the notebook open for questions.
