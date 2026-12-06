import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Field, { CONTROL_CLASSES } from "@/components/ui/Field";
import StatusChip from "@/components/ui/StatusChip";

describe("Button", () => {
  it("renders a primary button with a 44px minimum touch target", () => {
    render(<Button>Generate</Button>);
    const button = screen.getByRole("button", { name: "Generate" });
    expect(button).toHaveClass("min-h-11", "bg-teal-600");
  });

  it("supports secondary and destructive variants and disabled state", () => {
    render(
      <>
        <Button variant="secondary">Cancel</Button>
        <Button variant="destructive" disabled>
          Delete
        </Button>
      </>
    );
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveClass("border-slate-300");
    expect(screen.getByRole("button", { name: "Delete" })).toBeDisabled();
  });
});

describe("Card", () => {
  it("renders a bordered white card with the token radius", () => {
    render(<Card aria-label="Panel">body</Card>);
    const card = screen.getByLabelText("Panel");
    expect(card).toHaveClass("bg-card", "rounded-xl", "border-slate-200");
    expect(card).toHaveTextContent("body");
  });
});

describe("Field", () => {
  it("associates a visible label, hint, and field-level error with the control", () => {
    render(
      <Field label="Your request" hint="Required." error="Enter a request.">
        <input aria-label="Your request" className={CONTROL_CLASSES} />
      </Field>
    );
    expect(screen.getByText("Your request")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a request.");
    expect(screen.getByLabelText("Your request")).toHaveClass("focus:border-teal-600");
  });
});

describe("StatusChip", () => {
  it("renders each tone without colour-only meaning (text is always present)", () => {
    render(
      <>
        <StatusChip tone="positive">Live</StatusChip>
        <StatusChip tone="warning">Mock mode</StatusChip>
        <StatusChip tone="neutral">Connecting…</StatusChip>
      </>
    );
    expect(screen.getByText("Live")).toHaveClass("text-emerald-800");
    expect(screen.getByText("Mock mode")).toHaveClass("text-amber-800");
    expect(screen.getByText("Connecting…")).toHaveClass("text-slate-600");
  });
});
