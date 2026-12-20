# Four-minute judge walkthrough

## Before presenting

Start both servers using the [README](../README.md). Use only the three fictional cases. Check the network and provider quota. Keep the API key and terminal logs off screen. Confirm CASE001 has 10 documents and 24 indexed chunks. Select **Contradiction Intelligence → Analyze case** in advance and check for fallback warnings. Use **Evidence Explorer** to search TX41 and click **Hybrid ranking** to warm the retrieval model without asking Gemini. Return to Overview.

Leave the same browser tab open during the demo. Reloading clears session history. The first live response took almost 29 seconds during final verification. Start the question early and explain the retrieval process while it runs.

## 0:00–0:30 · Start with the decision

Open **Overview**, select **CASE001 · Suspicious financial transactions**.

> Imagine checking a payment when the treasury report and settlement ledger disagree. A convincing summary could hide the discrepancy. VeriTrace AI lets an investigator compare both original accounts and decide what needs follow-up.

Show the selected-case document, index and finding counts. Point to the synthetic indicator. Explain that findings are leads for review.

## 0:30–1:25 · Ask about TX41

Click **Ask AI assistant**. Select the first suggestion and press **Ask** once.

> What was the recorded amount for transaction TX41?

While it processes, explain that keyword and semantic retrieval rank evidence together, then the system checks each generated claim against the excerpts it can cite.

Show **Conflicting evidence** and **Limited validation**. The two recorded amounts differ by 350 LCR. Avoid declaring a correct amount.

## 1:25–2:05 · Follow both citations

1. Open CASE001-D01.pdf. Point to the highlighted excerpt at page 1, line 6, with 8,400 LCR.
2. Return through **AI Forensic Assistant**. Open CASE001-D03.csv row R1, with 8,750 LCR.
3. Return to the answer and expand **Claim validation**. Open **View audit**.

> Each statement matches its own source. That tells us why both claims are supported while the overall amount remains unresolved.

The viewer shows extracted text. It does not render the original PDF.

## 2:05–2:40 · Review the disagreement

Open **Contradiction Intelligence**. Choose the numerical category and select the TX41 settlement finding. Show the competing excerpts, source links, method and review choices. Leave the review unchanged.

> Analysts can record a discrepancy, an explanation or a false positive. A mismatch alone tells us nothing about intent.

## 2:40–3:20 · Compare a fact with an unsupported request

Return to **AI Forensic Assistant**. Choose the next question from **Suggestions** and press **Ask**.

> Which alias does the ledger list for TX41?

Show B17 and row R3. Then ask the final suggestion.

> What was the callback recipient's phone number?

Show insufficient evidence and the absence of a phone number. Explain that retrieval can find relevant text without establishing the requested fact.

## 3:20–4:05 · Reconstruct the case

Open **Investigation Timeline**. Contrast nine chronological CASE001 records with 22 uncertain or undated assertions. Follow an event reference if time permits.

Open **Knowledge Graph**. Set the focus to Transaction / TX41 and select Person / Nera Vossel as the destination. Show the two-hop path, the role assertion and source details. Mention that a graph path records an association and cannot establish guilt.

## 4:05–4:30 · Close with measured results

Open **Model Performance**.

> Hybrid retrieval reached 96.2% Recall@10 across the 48 answerable questions in a 60-question synthetic benchmark. Rules and hybrid detection tied on 60 labeled groups. Those results describe this demonstration dataset. We need independent testing before real investigative use.

If generation is unavailable, show the [captured live answer](phase10-live.png) and identify it as a prior run. Continue with the local evidence, timeline and graph. Never present the screenshot as a new response.
