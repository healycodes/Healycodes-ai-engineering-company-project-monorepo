import { ButtonLink } from "@/components/ui/ButtonLink";
import { Container } from "@/components/ui/Container";
import { errorPages } from "@/content/site";

export default function NotFound() {
  const copy = errorPages.notFound;
  return (
    <main className="min-h-screen flex items-center justify-center">
      <Container size="narrow" className="text-center space-y-5">
        <h1 className="font-heading text-3xl font-bold text-white">{copy.title}</h1>
        <p className="text-slate-400">{copy.body}</p>
        <ButtonLink href="/" size="sm">{copy.homeLabel}</ButtonLink>
      </Container>
    </main>
  );
}
