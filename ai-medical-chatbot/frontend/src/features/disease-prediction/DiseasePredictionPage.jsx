
import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  getDiseasePredictionInfo,
  requestDiseasePrediction,
} from "./api";
import "./DiseasePredictionPage.css";

const DISCLAIMER =
  "Educational demonstration using synthetic data. Not a medical diagnosis.";

export default function DiseasePredictionPage() {
  const [info, setInfo] = useState(null);
  const [infoError, setInfoError] = useState("");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState([]);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const selectionHeadingRef = useRef(null);

  useEffect(() => {
    let current = true;

    getDiseasePredictionInfo()
      .then((data) => {
        if (current) setInfo(data);
      })
      .catch((err) => {
        if (current) setInfoError(err.message);
      });

    return () => {
      current = false;
    };
  }, []);

  const filteredSymptoms = useMemo(() => {
    const symptoms = info?.symptoms || [];
    const query = search.trim().toLowerCase();

    return query
      ? symptoms.filter((symptom) =>
          symptom.toLowerCase().includes(query)
        )
      : symptoms;
  }, [info, search]);

  function toggleSymptom(symptom) {
    setSelected((current) =>
      current.includes(symptom)
        ? current.filter((item) => item !== symptom)
        : [...current, symptom]
    );

    setResult(null);
    setError("");
  }

  function clearSelection() {
    setSelected([]);
    setResult(null);
    setError("");
  }

  async function handlePredict(event) {
    event.preventDefault();

    if (!selected.length || !info?.available || loading) return;

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const prediction = await requestDiseasePrediction(selected);
      setResult(prediction);
    } catch (err) {
      setError(
        err.message || "The prediction request could not be completed."
      );
    } finally {
      setLoading(false);
    }
  }

  const isConflicting =
    result?.status === "abstained" &&
    result.message?.toLowerCase().includes("conflicting disease labels");

  return (
    <div className="disease-prediction-view">
      <div className="disease-prediction-page">

        <div className="prediction-intro">
          <span className="prediction-eyebrow">
            EDUCATIONAL ML DEMONSTRATION
          </span>

          <h2>Disease Prediction</h2>

          <p>
            Select symptoms to see the model's highest-ranked matches
            among the conditions represented in its training data.
          </p>
        </div>

        <div className="prediction-disclaimer" role="note">
          <strong>{DISCLAIMER}</strong>
          <span>
            This model was trained on generated data and has no clinical validation.
          </span>
        </div>

        {infoError && (
          <div
            className="prediction-state-card prediction-error"
            role="alert"
          >
            {infoError}
          </div>
        )}

        {!infoError && info && !info.available && (
          <div className="prediction-state-card" role="status">
            <strong>Prediction model unavailable</strong>
            <span>
              {info.message ||
                "The prediction model is currently unavailable."}
            </span>
          </div>
        )}

        {info?.available && (
          <form className="prediction-form" onSubmit={handlePredict}>

            <div className="prediction-selection-header">
              <div>
                <h3 ref={selectionHeadingRef} tabIndex={-1}>
                  Choose symptoms
                </h3>

                <p>
                  {selected.length} selected · choose up to 30
                </p>
              </div>

              <button
                type="button"
                className="prediction-clear-button"
                onClick={clearSelection}
                disabled={!selected.length}
              >
                Clear selection
              </button>
            </div>

            <label
              className="prediction-search-label"
              htmlFor="prediction-symptom-search"
            >
              Filter symptom list
            </label>

            <input
              id="prediction-symptom-search"
              className="prediction-search"
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search available symptoms"
            />

            <div
              className="prediction-symptom-list"
              aria-label="Available symptoms"
            >
              {filteredSymptoms.map((symptom) => (
                <label
                  className="prediction-symptom-option"
                  key={symptom}
                >
                  <input
                    type="checkbox"
                    checked={selected.includes(symptom)}
                    disabled={
                      !selected.includes(symptom) &&
                      selected.length >= 30
                    }
                    onChange={() => toggleSymptom(symptom)}
                  />

                  <span>{symptom}</span>
                </label>
              ))}

              {!filteredSymptoms.length && (
                <span className="prediction-empty-filter">
                  No matching symptoms.
                </span>
              )}
            </div>

            <button
              className="prediction-submit"
              type="submit"
              disabled={!selected.length || loading}
            >
              {loading ? "Checking model..." : "Show possible matches"}
            </button>
          </form>
        )}

        {error && (
          <div
            className="prediction-state-card prediction-error"
            role="alert"
          >
            {error}
          </div>
        )}

        {result?.status === "abstained" && (
          <div className="prediction-state-card" role="status">

            <strong>
              {isConflicting
                ? "No reliable matches available"
                : "Insufficient information for a reliable match"}
            </strong>

            {isConflicting ? (
              <p>
                This exact combination of symptoms is associated with
                multiple disease labels in the training dataset.
                CareAI cannot reliably distinguish between them, so
                it has not provided disease suggestions.
              </p>
            ) : (
              <p>
                The model could not find a sufficiently reliable match
                for the selected symptoms. This may happen when the
                combination is uncommon or has insufficient support
                in the training data.
              </p>
            )}

            <p>
              You can review your selected symptoms and try another
              combination. Do not change symptoms just to obtain
              a particular disease result.
            </p>

            <button
              type="button"
              className="prediction-clear-button"
              onClick={() => {
                setResult(null);
                selectionHeadingRef.current?.focus();
              }}
            >
              Modify symptom selection
            </button>
          </div>
        )}

        {result?.status === "matched" && (
          <section className="prediction-results" aria-live="polite">

            <h3>Possible model matches</h3>

            <p>{result.message}</p>

            <ol>
              {result.possible_matches.map((match) => (
                <li key={match.rank}>
                  <span className="prediction-disease">
                    {match.disease}
                  </span>
                </li>
              ))}
            </ol>

          </section>
        )}

        <footer className="prediction-attribution">
          <strong>Dataset attribution</strong>

          <span>
            Bran Stark, <em>Disease and symptoms dataset 2023</em>,
            Mendeley Data, DOI{" "}
            <a
              href="https://doi.org/10.17632/2cxccsxydc.1"
              target="_blank"
              rel="noreferrer"
            >
              10.17632/2cxccsxydc.1
            </a>
            , licensed under{" "}
            <a
              href="https://creativecommons.org/licenses/by/4.0/"
              target="_blank"
              rel="noreferrer"
            >
              CC BY 4.0
            </a>
            . Adapted for an educational ML demonstration; changes
            made. No endorsement is implied.
          </span>
        </footer>

      </div>
    </div>
  );
}
