---
name: fake-services
description: "Tests code that talks to outside services (payments, email, webhooks, AI, maps) with a local stand-in, without real keys, costs or messages. Use when building or testing such a connection."
---

# Fake services

1. **Do not build what exists.** First the service's own test tool (Stripe CLI, Firebase or Supabase locally), then a stand-in made from its
   official API description (Prism, WireMock), then recorded answers. Write your own small local server only for the rest.
2. The service's address comes from a setting. In tests it may only be `127.0.0.1` or `localhost`; anything else stops the test.
3. Made-up test keys only. A key that looks live stops the test.
4. The stand-in refuses unknown addresses and wrong data. A stand-in that accepts everything hides mistakes.
5. Test what goes wrong: the same webhook twice, wrong signature, "too many requests", slow answer, error 500, lost connection.
6. Check the result, not the steps: charged once, no mail to the wrong person, the order saved.
7. Say what this does not prove: login pages, real limits, and changes the service made since. One small live test before release covers that,
   with the owner's yes.

---
Idea from Garry Tan's gstack (github.com/garrytan/gstack, MIT), rewritten to work on its own. His version: `digital-twin`.
