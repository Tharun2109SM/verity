import { Studio } from "../studio/shell";
export default function Layout({ children }: { children: React.ReactNode }) {
  return <Studio>{children}</Studio>;
}
