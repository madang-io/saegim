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
          "pressureBar": 2.41, "flowLpm": 3.86, "quality": "good"}}
```

A suspected leak:

```json
{"type": "event.notify", "subscriptionId": "s-01", "eventId": "2", "event": "pipe.leak_suspected",
 "data": {"node": "a", "decidedBy": "model", "quality": "good",
          "window": {"end": "2026-12-12T05:12:08Z", "seconds": 64},
          "evidence": {"pressureBar": {"start": 2.41, "end": 2.33},
                       "flowLpm": {"start": 3.86, "end": 4.42}}}}
```

A stuck pressure sensor, caught by a firmware rule:

```json
{"type": "event.notify", "subscriptionId": "s-01", "eventId": "3", "event": "sensor.fault",
 "data": {"node": "b", "decidedBy": "rule", "sensor": "pressure",
          "quality": "bad", "qualityReason": "stuck",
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
| `decidedBy` | `model`, `rule` or `comparison`: how a verdict was reached. This is separate from the origin of the readings, which says who vouches for them |
| `window` | The end of the window the verdict is about, and its length in seconds |
| `observedAt` | The time of a single reading, in `node.state` |
| `quality`, `qualityReason` | How far the readings can be trusted, sent with every reading. See [Origin and quality of readings](#origin-and-quality-of-readings) |
| `evidence` | The readings behind the verdict, as start and end of the window, or the values compared. A model's verdict is harder to explain than a threshold's, so every event carries what led to it |
| Units | In the field name: `pressureBar`, `flowLpm`. See [Questions for DORAN](#questions-for-doran) |
| Pressure reference | Case 101 reports gauge pressure, relative to the atmosphere. A unit alone does not say this, so the node's capability description states the reference next to the unit, as discussed in [DORAN #26](https://github.com/madang-io/doran/issues/26). A requester that needs a specific reference does not use a reading whose reference is missing or different |

Times are UTC in RFC 3339 form when the node's clock has been set, for example by its gateway. A node that has not set its clock reports `uptimeMs`, the milliseconds since it started, instead of a time, and the gateway converts it.

## Origin and quality of readings

A requester decides whether a reading is usable, not the node or the gateway that sends it. To decide without asking again, it needs two things for every reading: who vouches for it, and whether the sensor considered it sound. For most readings the first does not change, so a node states it once in its capability description and repeats it in a reading only when it differs. The second can change from one reading to the next, so it travels with every reading.

| Sent | What | Case 101 |
| --- | --- | --- |
| Once, in the capability description | Default origin, unit and pressure reference | `node-measured`, `bar`, gauge |
| With every reading | Observation time, quality and its reason | `observedAt` or `window`, `quality`, `qualityReason` |
| With a reading, only when it differs from the default | Origin of the affected values | `"origin": {"flowLpm": "gateway-reported"}` |
| Not sent; a later capability on request | Why the origin differs, which sensor stood in, evidence behind a verification | To be designed |

Asking for origin only when needed would cost a round trip, could pair a reading with the origin of a later one, and leaves a requester that forgets to ask with readings it cannot use. Sending everything with every reading repeats the same facts on a constrained link.

### Quality, with every reading

| Value | Meaning | Case 101 example |
| --- | --- | --- |
| `good` | A sound measurement | Routine pressure and flow readings |
| `uncertain` | Measured, but doubtful | Sensor warming up, near the end of its range, just after the pump starts |
| `bad` | Must not be used | Sensor stuck, wire disconnected, value out of range |

`uncertain` and `bad` carry a `qualityReason`, such as `stuck`, `disconnected`, `outOfRange` or `warmingUp`. A requester can then set its own policy, for example to ignore `bad` readings and to keep `uncertain` ones out of alarm decisions. The three levels follow common practice in industrial protocols such as OPC UA.

### Origin, by default once per capability

| Value | Meaning | Case 101 example |
| --- | --- | --- |
| `node-measured` | Measured by the answering node with its own sensors, and the node is authenticated | Node A, an ESP32-C6 reading the sensors wired to it |
| `gateway-reported` | Relayed by a gateway; the sensor is not authenticated on its own | A simple BLE sensor behind the gateway |
| `sensor-verified` | The sensor is authenticated on its own, so its readings are attributable to it even through a gateway | A sensor that signs its readings, as a later extension |
| `derived` | Computed or decided rather than measured | `section.leak`, from the gateway comparing nodes A and B |

The values follow DORAN #28: readings from a downstream sensor that is not authenticated on its own count as gateway-reported. Signing each reading is too heavy for small sensors to require, so `sensor-verified` belongs in an extension that capable devices advertise (#27).

An illustration of the description for `pipe.read`. The description format itself is still open in #26:

```json
{"capability": "pipe.read", "origin": "node-measured",
 "readings": {"pressureBar": {"unit": "bar", "reference": "gauge"},
              "flowLpm": {"unit": "L/min"}}}
```

### When the origin of a value changes

Some sources do not have a fixed origin. A gateway may fall back to relaying a reading it could not verify, and a node may estimate a value while its sensor is faulty. A reading from such a source carries `origin` for each value whose origin differs from the default in the description. A requester reads the description first and lets `origin` in a reading override it.

The core message stays this small on purpose. Fallback conditions vary too much between devices to standardize now, so the reason for a fallback and the evidence behind a verification are left to a later capability that a requester can call on request.

Two fresh, `good` readings of the same value from sensor B behind the gateway, whose description gives `sensor-verified` as the default. The first is verified; the second is a gateway-only fallback:

```json
{"node": "b", "observedAt": "2026-12-13T05:20:00Z", "flowLpm": 3.86, "quality": "good"}
{"node": "b", "observedAt": "2026-12-13T05:20:00Z", "flowLpm": 3.86, "quality": "good",
 "origin": {"flowLpm": "gateway-reported"}}
```

A requester that requires sensor verification accepts only the first. A requester that accepts gateway-reported readings can use both.

A node that estimates flow from pressure while its flow sensor is stuck marks only the estimated value:

```json
{"node": "a", "observedAt": "2026-12-13T05:21:04Z", "pressureBar": 2.38, "flowLpm": 3.90,
 "quality": "good", "origin": {"flowLpm": "derived"}}
```

A requester that does not accept derived flow uses the pressure and ignores the flow.

### The five polling cases from DORAN #26

| Case in #26 | Origin | Time | Quality | Usable as a current reading |
| --- | --- | --- | --- | --- |
| 1. Fresh and valid, from an authenticated gateway | `gateway-reported` | Recent | `good` | Yes, as gateway-reported; not where independent provenance is required |
| 2. The same reading with verified sensor provenance | `sensor-verified` | Recent | `good` | Yes, if other checks pass |
| 3. Verified and valid, but stale | `sensor-verified` | Old | `good` | No, only as the last known value |
| 4. Verified and fresh, but invalid | `sensor-verified` | Recent | `bad` | No |
| 5. Verified and valid, but no observation time | `sensor-verified` | Missing | `good` | No |

Missing or unusable data is never read as zero flow.

## Rate and size

- A node sends at most one event per window, so at most one every 64 seconds, plus `node.state` once per subscription. A burst followed by a return to normal is two events.
- A verdict must hold for one window to be reported. A single noisy window does not toggle `pipe.normal` and back.
- Each example above is under 320 bytes without the spacing, small enough for the microcontroller to build in a fixed buffer. How many packets a message takes depends on the transport binding, which is not decided yet.

## Polling, for requesters that do not subscribe

A node also offers a capability that returns the current verdict and readings on request, in the same shape as `node.state`. A requester that does not support subscriptions, or a peer on an older protocol version (#27), can still read the node.

```json
{"type": "task.request", "requestId": "t-09", "capability": "pipe.read", "input": {}}
{"type": "task.response", "requestId": "t-09", "status": "succeeded",
 "result": {"node": "a", "verdict": "normal", "observedAt": "2026-12-12T05:20:00Z",
            "pressureBar": 2.40, "flowLpm": 3.85, "quality": "good"}}
```

## Questions for DORAN

These come from case 101 and are offered as input to #12 and #26.

1. **Units in descriptions (#26).** The first description profile uses only `type`, `properties` and `required`, which has no place for a unit. This draft puts units in field names, which works with that profile but cannot be read by a machine. Should the profile allow a unit for a number, for example as a UCUM code?
2. **Event descriptions (#12 and #26).** A subscriber needs to know the shape of `data` for each event as much as a requester needs a capability's input and result. Should `capabilityDescriptions` also describe events, or should events get their own descriptions?
3. **Event order (#12, question 2).** This draft makes `eventId` an increasing number within a subscription, so a subscriber can see a gap. Should DORAN require that, or leave `eventId` opaque?
4. **Time (#12, question 3).** Is the fallback of `uptimeMs` for a node without a set clock acceptable, or should DORAN define one way to report time?
5. **Sensors behind a gateway (#12, question 6).** This draft identifies them with a `node` field inside `data`. Should DORAN standardize that field, so every gateway uses the same name?
6. **Quality and origin vocabularies (#26 and #28).** This draft uses three quality levels, four origin values and a per-reading override for sources whose origin changes. Once case 101 has tried them, should DORAN define these vocabularies, so requesters can apply one policy to readings from any node?
