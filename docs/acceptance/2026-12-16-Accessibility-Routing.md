# Accessibility and command routing on POCO

16 December 2026 ICT · 5.1.57-nova · code 117 · protocol 2

## Change

The paired application dispatches commands in [UniversalExecutionCore](../../app/src/main/kotlin/com/mobilemcp/pro/service/UniversalExecutionCore.kt). The WebSocket listener continues to authenticate, check expiration, assign execution lanes and correlate replies. Terminal sessions and concurrent job status and cancellation retain their existing paths. A missing Accessibility instance previously prevented even launcher enumeration, validation of a job plan and retrieval of an already completed plan through job_run.

| Request | Behavior during a binding gap |
| --- | --- |
| Ping, core, device, capabilities, application list, staged APK install | Routed to the existing application handlers with their usual platform and integrity checks. |
| Activity launch | Can request launch without a UI tree. A request alone returns DISPATCHED and foreground_verified=false. Only an actual window observation can verify a foreground launch. |
| Navigation on an isolated display | Uses display-scoped shell navigation. A missing isolated display never redirects input to the physical display. |
| Window identity, UI observation, frame-dependent action, screenshot, physical global key | Require a live binding. A pre-dispatch binding failure includes enabled, bound, action_dispatched=false and a code. ACCESSIBILITY_DISABLED identifies a disabled setting. ACCESSIBILITY_UNBOUND identifies an enabled service without an attached runtime. |
| Native job | Validate and look up the plan hash before UI work. Return an existing receipt for a matching ID and plan. Wait for a live binding when an observation or a mutation requiring a verified UI postcondition needs it. |

All four current native step types have UI postconditions. The engine preserves the step, job and request budgets. Binding events and cancellation wake the waiting worker. A timeout before dispatch produces no receipt for that step. Lost acknowledgements or unobserved postconditions after dispatch remain uncertain. The engine never retries an admitted action on rebind. An attached service can still lack a usable window, so the existing window, lock, snapshot and geometry checks remain necessary.

## Reproduction

With the paired Termux runtime, active ADB, an unlocked phone and Clock off the physical foreground, run the following from the companion directory. The routing test temporarily removes only NOVA from the enabled Accessibility service list. Obtain the device owner's consent for that interruption. The existing recovery helper restores the list in a finally block and checks the new binding generation.

```sh
python tests/device_routing.py
python tests/device_connectivity.py
python tests/device_connectivity.py --embedded
```

## Device evidence

The live phone reported 5.1.56, code 116. The POCO checkout and origin/rebirth at a5b306e had identical source trees despite distinct commit IDs. The private companion still had six files matching 5.1.52. Those files were backed up and synchronized. Only release fields changed in the private contract. The ARM64 build reused the existing Node payload whose archive SHA-256 matched the installed 5.1.56 archive. The release signer was verified and the signed APK matched the package installed on the phone.

```text
5.1.57 SHA-256  2246bb2368f0f5615d37b3c23ca5d6aa93bf7c9c87e6681a1a13b649b5642fde
```

- The listener returned through package replacement. ADB, Binder shell, the embedded RDC client and Debian on a managed display recovered. The physical foreground remained unchanged.
- [One controlled service cycle](../../runtime/tests/device_routing.py) verified the disabled state using the existing paired client. Application discovery, shell probe, compute status, invalid-plan rejection and same-plan receipt retrieval passed. Four UI commands returned ACCESSIBILITY_DISABLED before dispatch. A secondary Clock launch reported DISPATCHED without claiming foreground verification.
- The 400 ms observation job expired without dispatch. A separate waiting job was cancelled. Both outcomes were expected negative tests. A third UI job accepted while disabled remained PREPARED, then completed with exactly one observation receipt after the original service list was restored. The binding generation advanced from 1 to 2. Resubmitting the completed plan returned its unchanged receipt.
- The enabled-but-unbound error branch was verified by a Kotlin test. The hardware test observed the disabled state and successful rebind. It did not isolate the short interval between enabling the service and Android delivering its callback.
- A new hosted command through NOVA enumerated 159 launchable apps, checked zero active jobs, ran Python on Debian with result 42, verified the guest SSH service and read Android shell UID 2000.
- The POCO build passed 61 Android unit tests. The deployment checkout passed 20 Python tests, 16 Node tests and six direct retry cases.
- The unchanged Clock and Settings workflows passed over ADB on displays 6–7 and Embedded Shell on displays 8–9. Ten JPEGs passed the geometry and mapping assertions. One callback timeout recovered, along with six capture interval rejections. No internal capture errors were recorded.
