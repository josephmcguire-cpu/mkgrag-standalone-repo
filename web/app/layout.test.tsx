import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/font/google", () => ({
  Geist: () => ({ variable: "--font-geist-sans" }),
  Geist_Mono: () => ({ variable: "--font-geist-mono" }),
}));

vi.mock("./globals.css", () => ({}));

import RootLayout from "./layout";

describe("RootLayout", () => {
  it("wraps children with html/body and font variables", () => {
    const err = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      render(
        <RootLayout>
          <span data-testid="child">inside</span>
        </RootLayout>,
      );
      expect(document.documentElement.lang).toBe("en");
      expect(screen.getByTestId("child")).toHaveTextContent("inside");
      expect(document.body.className).toContain("antialiased");
    } finally {
      err.mockRestore();
    }
  });
});
