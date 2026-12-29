import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import { chat } from "../lib/api";
import { Chat } from "./Chat";

vi.mock("../lib/api", () => ({
  chat: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

test("shows food and household inventory guidance and suggested questions", () => {
  render(<Chat />);

  expect(
    screen.getByRole("heading", { name: "Smart Inventory Assistant" }),
  ).toBeInTheDocument();
  expect(
    screen.getByText(/saved food, groceries, and daily household essentials/i),
  ).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: "Which products expire this month?" }),
  ).toBeInTheDocument();
  expect(screen.queryByText(/medicine inventory/i)).not.toBeInTheDocument();
});

test("submits a suggested question and displays database facts", async () => {
  vi.mocked(chat).mockResolvedValue({
    answer: "You have 1 saved food and household product.",
    query_type: "product_count",
    facts: {
      count: 1,
      products: [{ name: "Aavin Milk", category: "food" }],
    },
  });
  render(<Chat />);

  fireEvent.click(
    screen.getByRole("button", { name: "How many products are in my inventory?" }),
  );
  expect(screen.getByLabelText("Question")).toHaveValue(
    "How many products are in my inventory?",
  );
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));

  expect(await screen.findByText("You have 1 saved food and household product."))
    .toBeInTheDocument();
  expect(chat).toHaveBeenCalledWith("How many products are in my inventory?");
  fireEvent.click(screen.getByText("Database facts used"));
  expect(screen.getByText(/Aavin Milk/)).toBeInTheDocument();
});

test("replaces the prior local answer when a new question is submitted", async () => {
  vi.mocked(chat)
    .mockResolvedValueOnce({
      answer: "Previous inventory response",
      query_type: "product_count",
      facts: {},
    })
    .mockResolvedValueOnce({
      answer: "No matching food or household products were found in your saved inventory.",
      query_type: "product_count",
      facts: { count: 0, products: [] },
    });
  render(<Chat />);

  const question = screen.getByLabelText("Question");
  fireEvent.change(question, {
    target: { value: "How many products are in my inventory?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("Previous inventory response")).toBeInTheDocument();

  fireEvent.change(question, {
    target: { value: "Which products expire this month?" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(
    await screen.findByText(
      "No matching food or household products were found in your saved inventory.",
    ),
  ).toBeInTheDocument();
  expect(screen.queryByText("Previous inventory response")).not.toBeInTheDocument();
});
