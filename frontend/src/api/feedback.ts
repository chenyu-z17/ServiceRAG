import { ENDPOINTS } from "./endpoints";
import { apiRequest } from "./http";
import type { FeedbackRequest, FeedbackResponse } from "./types";

export const feedbackApi = {
  submit(body: FeedbackRequest): Promise<FeedbackResponse> {
    return apiRequest<FeedbackResponse>(ENDPOINTS.feedback, {
      method: "POST",
      body,
    });
  },
};
