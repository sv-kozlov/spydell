# Interface and user journey

[Choosing a method](index.md)

<a id="доступность-и-локализация"></a>

## Accessibility and localization

When you change a screen, complete the action using the keyboard. Check each control’s name and role, focus order, error announcements and where focus returns after a dialog closes. Check contrast and zoom against project requirements. For a mockup, flag checks that need a running application.

Try a long translation, different plural forms and local date formats. If the product supports right-to-left scripts, check reading order and arrow direction. Users must be able to complete the same journey, spot an error and correct it without losing data.

<a id="состояние-клиента-и-api"></a>

## Client state and the API

For [waiting and outcomes](../journeys.md#expectations-and-outcome), test a delayed response, disconnection after submission and return before retry. Check that the confirmed effect occurs once.

If a screen loads data asynchronously, describe how it distinguishes the initial load, a refresh of visible data, an empty response, a failure and an unconfirmed change. Check that the cache key accounts for the account, filter and page.

Open A, then B, and deliver the response for A last. Then reject the first of two optimistic updates. Check that the screen still shows B, the rollback preserves the second change and a fresh read matches the confirmed result. Keep only visible behavior and the recovery path in the CJM.

<a id="диагностика-клиентского-сбоя"></a>

## Diagnosing client failures

For a critical step, link the build version, navigation transition, last action, error category and anonymized attempt ID. Distinguish rendering failures, network failures and service rejections. Define which part of the screen must remain available.

Use a test case to check recovery, map the stack trace to the correct build’s source and link it to the request. Make sure rendering again does not produce a false series of independent failures. Check which cases sampling misses and whether reports expose field values or tokens.

<a id="работа-без-сети"></a>

## Offline use

If a record stays on the device, distinguish a local save, a pending change, a conflict and confirmation. Identify the source of truth for each state and the rule for resolving concurrent edits. When a user follows a notification, recheck the object’s current state and access rights.

Save a change offline, restart the app, edit the same object on another device and reconnect. Check the conflict outcome, queue recovery after an interruption and isolation across account switches. Users can see which version the system accepted and what they can still recover.
