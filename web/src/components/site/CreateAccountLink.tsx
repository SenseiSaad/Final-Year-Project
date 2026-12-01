import { TransitionLink } from "@/components/motion/TransitionLink";
import { buttonStyles } from "@/components/ui/Button";

export function CreateAccountLink() {
  return (
    <TransitionLink href="/signup" className={buttonStyles({})}>
      Create an account
    </TransitionLink>
  );
}
