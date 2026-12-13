# Case 101 · Events

**Status** — Draft for discussion · **Date** 2026-12-12

This note proposes what a case 101 node reports over DORAN: which events, what each one carries, and how often. It builds on two DORAN proposals that are still open, event subscriptions ([#12](https://github.com/madang-io/doran/issues/12)) and capability descriptions ([#26](https://github.com/madang-io/doran/issues/26)), and uses their current message shapes. Where case 101 needs something those proposals have not settled, the note says so in [Questions for DORAN](#questions-for-doran).

## What a node reports

A node classifies every 64-second window of pressure and flow, and its firmware applies simple rules, such as catching a sensor stuck at one value. It reports a **change**, not every window: an event is sent when the verdict differs from the previous window's. A window that stays normal sends nothing.

| Event | Sent when | Decided by |
| --- | --- | --- |
| `pipe.leak_suspected` | A small, lasting rise in flow with a slight fall in pressure | Model |
| `pipe.burst` | A sharp rise in flow with a pressure drop and ringing | Model |
| `pipe.demand_change` | A gradual rise in flow that pressure follows | Model |
| `sensor.fault` | A reading that the other sensor contradicts, a dropout, a spike or a stuck value | Model or rule |
| `pipe.normal` | The verdict returns to normal after any of the events above | Model |
| `node.state` | Once, right after a subscription starts | Firmware |

`node.state` carries the current verdict and readings, so a subscriber knows where things stand after connecting or after a gap. It follows the agreement in #12 that a disconnect is a gap in observation and that missed events are not replayed.

A node cannot locate a leak by itself: a rise in flow at node A may be a leak between A and B, or demand beyond B. The gateway compares the nodes and reports the located event:

| Event | Sent by | Sent when |
| --- | --- | --- |
| `section.leak` | Gateway | Flow entering a section exceeds flow leaving it by more than a set margin, over several windows |

## Message examples

Subscribing, as proposed in #12:

```json
{"type": "events.subscribe", "requestId": "s-01", "events": ["pipe.leak_suspected", "pipe.burst", "sensor.fault", "pipe.normal", "node.state"]}
{"type": "events.subscribe.response", "requestId": "s-01", "status": "succeeded"}
```

The state report that follows at once:

```json
{"type": "event.notify", "subscriptionId": "s-01", "eventId": "1", "event": "node.state",
 "data": {"node": "a", "verdict": "normal", "observedAt": "2026-12-12T05:10:00Z",
          "pressureBar": 2.41, "flowLpm": 3.86}}
```

A suspected leak:

```json
{"type": "event.notify", "subscriptionId": "s-01", "eventId": "2", "event": "pipe.leak_suspected",
 "data": {"node": "a", "decidedBy": "model",
          "window": {"end": "2026-12-12T05:12:08Z", "seconds": 64},
          "evidence": {"pressureBar": {"start": 2.41, "end": 2.33},
                       "flowLpm": {"start": 3.86, "end": 4.42}}}}
```

A stuck pressure sensor, caught by a firmware rule:

```json
{"type": "event.notify", "subscriptionId": "s-01", "eventId": "3", "event": "sensor.fault",
 "data": {"node": "b", "decidedBy": "rule", "sensor": "pressure", "fault": "stuck",
          "window": {"end": "2026-12-12T05:13:12Z", "seconds": 64},
          "evidence": {"pressureBar": {"start": 2.37, "end": 2.37}, "identicalReadings": 41}}}
```

A leak located by the gateway, comparing two nodes:

```json
{"type": "event.notify", "subscriptionId": "s-07", "eventId": "12", "event": "section.leak",
 "data": {"section": {"from": "a", "to": "b"}, "decidedBy": "comparison",
          "window": {"end": "2026-12-12T05:16:24Z", "seconds": 256},
          "evidence": {"flowLpm": {"a": 4.42, "b": 3.88, "difference": 0.54}}}}
```

## Fields

| Field | Meaning |
| --- | --- |
| `node` | The node's name within its site, needed when a gateway reports for several nodes (#12, question 6) |
| `decidedBy` | `model`, `rule` or `comparison`, so a receiver knows how much to trust the verdict and how to explain it |
| `window` | The end of the window the verdict is about, and its length in seconds |
| `observedAt` | The time of a single reading, in `node.state` |
| `evidence` | The readings behind the verdict, as start and end of the window, or the values compared. A model's verdict is harder to explain than a threshold's, so every event carries what led to it |
| Units | In the field name: `pressureBar`, `flowLpm`. See [Questions for DORAN](#questions-for-doran) |
| Pressure reference | Case 101 reports gauge pressure, relative to the atmosphere. A unit alone does not say this, so the node's capability description states the reference next to the unit, as discussed in [DORAN #26](https://github.com/madang-io/doran/issues/26). A requester that needs a specific reference does not use a reading whose reference is missing or different |

Times are UTC in RFC 3339 form when the node's clock has been set, for example by its gateway. A node that has not set its clock reports `uptimeMs`, the milliseconds since it started, instead of a time, and the gateway converts it.

## Rate and size

- A node sends at most one event per window, so at most one every 64 seconds, plus `node.state` once per subscription. A burst followed by a return to normal is two events.
- A verdict must hold for one window to be reported. A single noisy window does not toggle `pipe.normal` and back.
- Each example above is under 300 bytes without the spacing, small enough for the microcontroller to build in a fixed buffer. How many packets a message takes depends on the transport binding, which is not decided yet.

## Polling, for requesters that do not subscribe

A node also offers a capability that returns the current verdict and readings on request, in the same shape as `node.state`. A requester that does not support subscriptions, or a peer on an older protocol version (#27), can still read the node.

```json
{"type": "task.request", "requestId": "t-09", "capability": "pipe.read", "input": {}}
{"type": "task.response", "requestId": "t-09", "status": "succeeded",
 "result": {"node": "a", "verdict": "normal", "observedAt": "2026-12-12T05:20:00Z",
            "pressureBar": 2.40, "flowLpm": 3.85}}
```

## Questions for DORAN

These come from case 101 and are offered as input to #12 and #26.

1. **Units in descriptions (#26).** The first description profile uses only `type`, `properties` and `required`, which has no place for a unit. This draft puts units in field names, which works with that profile but cannot be read by a machine. Should the profile allow a unit for a number, for example as a UCUM code?
2. **Event descriptions (#12 and #26).** A subscriber needs to know the shape of `data` for each event as much as a requester needs a capability's input and result. Should `capabilityDescriptions` also describe events, or should events get their own descriptions?
3. **Event order (#12, question 2).** This draft makes `eventId` an increasing number within a subscription, so a subscriber can see a gap. Should DORAN require that, or leave `eventId` opaque?
4. **Time (#12, question 3).** Is the fallback of `uptimeMs` for a node without a set clock acceptable, or should DORAN define one way to report time?
5. **Sensors behind a gateway (#12, question 6).** This draft identifies them with a `node` field inside `data`. Should DORAN standardize that field, so every gateway uses the same name?
