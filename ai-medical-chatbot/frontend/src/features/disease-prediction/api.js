const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export async function getDiseasePredictionInfo() {
  const response = await fetch(`${API}/api/predictions/disease/info`);

  if (!response.ok) {
    throw new Error("Could not check the prediction model status.");
  }

  return response.json();
}

export async function requestDiseasePrediction(symptoms) {
  const response = await fetch(`${API}/api/predictions/disease`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symptoms })
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || "The prediction request could not be completed.");
  }

  return data;
}