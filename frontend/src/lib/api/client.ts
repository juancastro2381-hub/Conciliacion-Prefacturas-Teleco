/**
 * Cliente HTTP base — wrapper tipado sobre fetch.
 * Apunta al backend FastAPI.
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiClientError extends Error {
  constructor(
    public status: number,
    public detail: string,
    public code?: string,
    public data?: Record<string, unknown>
  ) {
    super(`API Error ${status}: ${detail}`);
    this.name = "ApiClientError";
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    let code: string | undefined;
    let data: Record<string, unknown> | undefined;
    try {
      const errBody = await response.json();
      if (typeof errBody.detail === "string") {
        detail = errBody.detail;
      } else if (errBody.detail && typeof errBody.detail === "object") {
        const detailObj = errBody.detail as Record<string, unknown>;
        detail =
          typeof detailObj.message === "string" ? detailObj.message : detail;
        code =
          typeof detailObj.error_code === "string"
            ? detailObj.error_code
            : (errBody.code as string | undefined);
        data = detailObj;
      } else if (typeof errBody.message === "string") {
        detail = errBody.message;
        data = errBody as Record<string, unknown>;
      }
      code =
        code ??
        (typeof errBody.error_code === "string"
          ? errBody.error_code
          : (errBody.code as string | undefined));
    } catch {
      // No JSON body
    }
    throw new ApiClientError(response.status, detail, code, data);
  }

  // 204 No Content
  if (response.status === 204) {
    return undefined as unknown as T;
  }

  return response.json() as Promise<T>;
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  return handleResponse<T>(response);
}

export async function apiPost<T, B = unknown>(
  path: string,
  body: B
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handleResponse<T>(response);
}

export async function apiDelete(path: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
  });
  return handleResponse<void>(response);
}

export async function apiPostMultipart<T>(
  path: string,
  formData: FormData
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    body: formData,
  });
  return handleResponse<T>(response);
}

