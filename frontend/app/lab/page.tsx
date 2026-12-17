import Workspace from "./workspace";
export default async function Lab({
  searchParams,
}: {
  searchParams: Promise<{ mode?: string }>;
}) {
  return (
    <Workspace
      initial={(await searchParams).mode === "custom" ? "custom" : "cricket"}
    />
  );
}
