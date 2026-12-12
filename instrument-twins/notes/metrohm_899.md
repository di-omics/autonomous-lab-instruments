# Metrohm 899 Coulometer

Hall id: metrohm-899-coulometer

The backend implements the status query in sections 9.8 and 9.8.1 of the 899 manual. One read returns the current state and message identifier. The simulator keeps the state fixed for an episode. Synthetic link faults exercise retries. The source documents the wire format and examples. Reply latency and the read deadline are assumptions recorded in `params/metrohm_899.json`. [Metrohm 899 manual, printed pages 101 and 102](https://www.metrohm.com/content/dam/metrohm/shared/documents/manuals/88/88998001EN.pdf#page=111)

## First check on a real unit

On an idle instrument, record its model and firmware, the displayed state, a timestamped status request and the complete reply. Compare the state and message against the display. The manual specifies the RS-232/2 connection on the adapter. A future recording of an operator message would check whether the parser preserves the identifier as displayed. This benchmark covers status observation only. The twin has no titration or other measurement model.
