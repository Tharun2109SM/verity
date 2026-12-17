"use client";
import { Board, NoRun } from "../../studio/results";
import { useDesk } from "../../studio/ui";
export default function Compare() {
  return useDesk().study ? <Board /> : <NoRun title="Compare answers" />;
}
