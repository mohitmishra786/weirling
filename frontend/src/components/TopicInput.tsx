"use client";
import { type ClipboardEvent, useState } from "react";
import { splitTopics } from "../lib/topics";

/** Adds one topic or many: a comma, semicolon or Enter finishes a topic, and a
 *  pasted list becomes one topic per entry. */
export function TopicInput({ onAdd }: { onAdd: (topics: string[]) => void }) {
  const [value, setValue] = useState("");

  const add = (text: string) => {
    const topics = splitTopics(text);
    if (topics.length) onAdd(topics);
  };
  const type = (text: string) => {
    // Whatever follows the last separator is still being typed.
    const end = Math.max(text.lastIndexOf(","), text.lastIndexOf(";"));
    if (end >= 0) add(text.slice(0, end));
    setValue(text.slice(end + 1).trimStart());
  };
  const paste = (e: ClipboardEvent<HTMLInputElement>) => {
    // A one-line input drops line breaks, so a pasted list is read directly.
    const text = e.clipboardData.getData("text");
    if (!/[,;\n]/.test(text)) return;
    e.preventDefault();
    add(value + text);
    setValue("");
  };

  return (
    <form
      className="flex gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        add(value);
        setValue("");
      }}
    >
      <input
        type="text"
        className="input min-w-0 flex-1"
        value={value}
        onChange={(e) => type(e.target.value)}
        onPaste={paste}
        placeholder="Add topics, separated by commas"
        aria-label="Add topics"
      />
      <button type="submit" className="btn-primary">
        Add
      </button>
    </form>
  );
}
