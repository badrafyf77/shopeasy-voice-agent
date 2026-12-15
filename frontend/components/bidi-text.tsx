import { Fragment } from "react";

const ARABIC = /(?=\p{L})\p{Script=Arabic}/u;
// Keep Latin phrases and numeric groups together, including spaces and punctuation between their words.
// Leave sentence punctuation outside the isolate so it follows the surrounding text's direction.
const LTR_RUN = /([\p{Script=Latin}\p{Nd}](?:[\p{Script=Latin}\p{Nd}\p{M}'’.,:;!?()/+ –-]*[\p{Script=Latin}\p{Nd}\p{M}])?)/gu;

/** Right to left as soon as a line has Arabic letters, even when it starts with a French or English word
 * ("auto" would take the first letter and flip the line to LTR). */
export const textDir = (text: string): "rtl" | "ltr" => (ARABIC.test(text) ? "rtl" : "ltr");

/** Code-switched Darija shown in the right order: the line is RTL, and each Latin run is isolated (<bdi>), so
 * its words stay together and its punctuation does not jump to the other end. */
export function BidiText({ text }: { text: string }) {
  if (textDir(text) === "ltr") return <>{text}</>;
  return (
    <>
      {text.split(LTR_RUN).map((part, i) =>
        i % 2 ? (
          <bdi key={i} dir="ltr">
            {part}
          </bdi>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}
