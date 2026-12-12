/** Shared API client helpers using same-origin cookies and relative /api URLs. */

export async function readApiError(response, fallbackMessage) {
  try {
    const contentType = response.headers.get("content-type") || "";
    if (contentType.toLowerCase().includes("application/json")) {
      const data = await response.json();
      let detail = fallbackMessage;
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
      const fieldMessage = Object.values(data?.errors || {}).find((value) => typeof value === "string");
      return {
        detail: fieldMessage || detail,
        errors: data?.errors && typeof data.errors === "object" ? data.errors : null,
      };
    }
  } catch {
    // Ignore JSON parse failures and use fallback message.
  }
  return { detail: fallbackMessage, errors: null };
}

export async function apiJson(url, options = {}) {
  const { headers, ...rest } = options;
  const response = await fetch(url, {
    credentials: "same-origin",
    headers: {
      ...(options.body && !(options.body instanceof URLSearchParams)
        ? { "Content-Type": "application/json" }
        : {}),
      ...headers,
    },
    ...rest,
  });

  if (response.status === 401) window.dispatchEvent(new Event("auraa:expired"));
  if (!response.ok) {
    const err = await readApiError(response, `Request failed (${response.status}).`);
    const error = new Error(err.detail);
    error.status = response.status;
    error.errors = err.errors;
    throw error;
  }

  if (response.status === 204) {
    return null;
  }
  return response.json();
}

export function parseDownloadFilename(dispositionHeader, fallback = "auraa-proposal.pdf") {
  if (!dispositionHeader) return fallback;
  const match = dispositionHeader.match(/filename="?([^";]+)"?/i);
  return match?.[1]?.trim() || fallback;
}

export async function downloadProtectedPdf(url) {
  const response = await fetch(url, {
    method: "GET",
    credentials: "same-origin",
  });
  if (response.status === 401) window.dispatchEvent(new Event("auraa:expired"));
  const contentType = (response.headers.get("content-type") || "").toLowerCase();
  if (!response.ok || !contentType.includes("application/pdf")) {
    const err = await readApiError(
      response,
      "Could not download the official PDF. Please try again."
    );
    throw new Error(err.detail);
  }

  const blob = await response.blob();
  if (blob.size === 0) {
    throw new Error("Received an empty PDF file.");
  }

  const filename = parseDownloadFilename(response.headers.get("content-disposition"));
  const blobUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

