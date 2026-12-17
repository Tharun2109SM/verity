import { Inspector } from "../../../studio/inspector";
export default async function TracePage({
  params,
}: {
  params: Promise<{ traceId: string }>;
}) {
  return <Inspector id={(await params).traceId} />;
}
