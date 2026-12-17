import { useCallback, useEffect, useState } from "react";
import "../../styles/operator.css";
import { api } from "../../lib/api";
import type { Operator } from "../../lib/types";
import OperatorWorkspace from "./OperatorWorkspace";
import { FALLBACK_OPERATORS, readStoredOperator, storeOperator } from "./operatorMeta";

/**
 * `/operator` entry point. Owns the selected operator id (persisted in
 * localStorage) and the workspace switcher list, then hands off to a keyed
 * OperatorWorkspace so switching operators starts a clean polling session.
 */
export default function OperatorApp() {
  const [operatorId, setOperatorId] = useState<string>(() => readStoredOperator());
  const [operators, setOperators] = useState<Operator[]>(FALLBACK_OPERATORS);

  useEffect(() => {
    let cancelled = false;
    api
      .getOperators()
      .then((response) => {
        if (cancelled) return;
        if (Array.isArray(response.operators) && response.operators.length > 0) {
          const list = response.operators;
          setOperators(list);
          setOperatorId((current) => {
            if (list.some((op) => op.id === current)) return current;
            const fallback = list.find((op) => op.id === "jozi-metro") ?? list[0];
            storeOperator(fallback.id);
            return fallback.id;
          });
        }
      })
      .catch(() => {
        /* Keep the fallback switcher; the overview poll surfaces API errors with a retry. */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleSwitchOperator = useCallback((next: string) => {
    setOperatorId(next);
    storeOperator(next);
  }, []);

  return (
    <OperatorWorkspace
      key={operatorId}
      operatorId={operatorId}
      operators={operators}
      onSwitchOperator={handleSwitchOperator}
    />
  );
}
