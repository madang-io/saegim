# Edge node forms

**Status** — Draft for discussion · **Date** 2026-12-09

Saegim plans for three forms of edge node, because a simple sensor and a programmable device have different needs. A device that must handle changing requests runs DORAN on a microcontroller. A sensor with a fixed job can skip the microcontroller: either a fixed circuit answers a small set of DORAN requests, or the sensor sends compact binary events to a nearby gateway that speaks DORAN on its behalf. For simple sensors, this note recommends the gateway form first.

## Why one form is not enough

A simple sensor offers a fixed set of results. A vibration sensor reports whether a machine runs abnormally and when. A radar sensor reports whether a room is occupied. Its capabilities and response format do not change after manufacture, so a general-purpose processor that parses arbitrary requests may cost more area, power and money than the job needs.

Other devices do need flexibility. A camera that learns new inspection tasks, or a device that must follow DORAN as it gains authentication and new message kinds, needs software that can be updated.

## The three forms

### 1. Full node

A microcontroller runs a DORAN node built on DORAN's Rust implementation. It parses requests, validates them as the specification requires, calls the inference engine and replies over a transport such as a serial link or TCP.

- **On the device:** sensor, inference engine, microcontroller, radio or wired link.
- **Strengths:** handles any request DORAN defines, and firmware updates follow the specification as it changes.
- **Limits:** the microcontroller adds cost and area, and parsing JSON on a small device needs memory budgets that DORAN does not define yet.

### 2. Fixed-function node

A state machine in hardware answers a fixed set of DORAN requests. Responses are templates with a few fields filled in. The circuit copies the bytes of `requestId` from the request into the reply without decoding them, and writes sensor results as fixed fields.

- **On the device:** sensor, inference engine, a hardwired DORAN responder, link.
- **Strengths:** no processor and no firmware. Suits sensors made in large numbers with one fixed job.
- **Limits:**
  - DORAN messages are JSON with free key order, optional extra fields to ignore, nested objects and escapes. Even a fixed set of requests needs a streaming JSON tokenizer in hardware, not a simple pattern match.
  - DORAN currently runs over TCP. A TCP/IP stack in hardware is large for a simple sensor.
  - A circuit cannot be updated. DORAN has already changed its transport once and will add authentication and protection between devices. A fixed-function node can only follow a specification version that has stopped changing.

### 3. Sensor behind a gateway

The sensor has no DORAN logic at all. It sends short binary frames, such as an event code, a value and a sequence number, over a simple link. A nearby gateway, such as a microcontroller hub, a phone or an edge server, collects frames from many sensors and acts as the DORAN node for them. It advertises their capabilities, answers requests and sends their events to subscribers.

- **On the sensor:** sensor, inference engine, a fixed binary frame encoder, link.
- **On the gateway:** a full DORAN node, with a driver per sensor type.
- **Strengths:**
  - The lowest cost and power on the sensor. It needs no JSON, no TCP and no processor.
  - When DORAN changes, only gateway software changes. Sensors already in the field keep working.
  - The frame format is small and fixed, so it is a good candidate to carve into silicon.
- **Limits:** the sensor depends on a gateway nearby. The gateway, not the sensor, is the DORAN node that peers see, so a peer must trust the gateway's report of what the sensor observed.

## Comparison

| | Full node | Fixed-function node | Sensor behind a gateway |
| --- | --- | --- | --- |
| Where DORAN runs | On the device | In a fixed circuit on the device | On the gateway |
| Processor on the device | Yes | No | No |
| Follows DORAN changes | Firmware update | No | Gateway software update |
| Main hardware cost | Microcontroller and memory | JSON tokenizer and network stack | Frame encoder only |
| Best fit | Devices whose tasks change | Mass-produced sensors once DORAN is stable | Simple sensors in fixed installations |

## Where the power goes

Removing the microcontroller saves less power than it may seem. A small microcontroller that sleeps between events draws very little. On a battery sensor, the radio and the inference engine usually dominate: every byte sent keeps the radio on, and every inference keeps the engine busy. The largest savings come from sending fewer and shorter messages and from running inference only when the sensor input changes.

That is why the gateway form suits simple sensors best: it removes the processor and also shrinks every message on the radio link. Saegim will measure the actual split on the first boards before drawing firmer conclusions.

## What DORAN needs from this

1. **Events.** DORAN today only lets a requester ask and an executor answer. A sensor detects events at times nobody can predict, and asking repeatedly wastes radio time and adds delay. DORAN needs a way for a node to subscribe to events and for the other node to report them as they happen. Saegim proposes this in the DORAN repository.
2. **Limits for constrained nodes.** A maximum message size and limits on outstanding requests, already planned as an RFC in [DORAN #9](https://github.com/madang-io/doran/issues/9).
3. **Later, a compact encoding.** A fixed-function node would be far simpler with a canonical binary encoding than with free-form JSON. This depends on DORAN's experience with the JSON binding and is not proposed yet.

## Recommended order

1. **Full node first.** Run a DORAN node on a microcontroller board using DORAN's Rust implementation, as planned in the README. It shows what a constrained node needs from the protocol.
2. **Gateway form next.** Define the sensor frame format and build a gateway driver for one sensor type, with an inference engine that produces events.
3. **Fixed-function node last.** Consider it once DORAN has stable versions, events and a decision on encoding, and only for a sensor that is worth carving into silicon.

## Open questions

- What should the sensor frame format contain at minimum: sensor ID, event code, value, sequence number, timestamp, checksum?
- Should the gateway sign or label reports so a peer can tell that they come from a specific sensor, and how does that connect to later work on signing results inside the chip?
- Which link should the gateway form target first: UART for wired sensors, or BLE for battery sensors?
