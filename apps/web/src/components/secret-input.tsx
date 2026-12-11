"use client";

import { useSyncExternalStore, type ComponentProps } from "react";

const never = () => () => {};

/**
 * A field for a service's key or password. As a password field, browsers' password
 * managers (Safari ignores autocomplete="off") offer the person's own sign-ins for it, and
 * could fill one in. So it is a text field drawn as dots, which they leave alone; where a
 * browser cannot draw the dots it stays a password field.
 */
export function SecretInput(props: Omit<ComponentProps<"input">, "type">) {
  // On the server, and while the page hydrates, a password field; then dots where supported.
  const dots = useSyncExternalStore(
    never,
    () => CSS.supports("-webkit-text-security", "disc"),
    () => false,
  );
  return (
    <input
      autoComplete="off"
      {...props}
      type={dots ? "text" : "password"}
      spellCheck={false}
      autoCapitalize="off"
      autoCorrect="off"
      data-secret=""
      data-1p-ignore=""
      data-lpignore="true"
      data-bwignore=""
    />
  );
}
