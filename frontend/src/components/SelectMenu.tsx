import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { ChevronDown } from "lucide-react";

interface SelectMenuProps<Value extends string> {
  label: string;
  value: Value;
  onChange: (value: Value) => void;
  options: { value: Value; label: string }[];
  testId: string;
  disabled?: boolean;
}

export function SelectMenu<Value extends string>({
  label,
  value,
  onChange,
  options,
  testId,
  disabled = false,
}: SelectMenuProps<Value>) {
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const containerRef = useRef<HTMLDivElement>(null);
  const typeahead = useRef("");
  const typeaheadTimer = useRef<number | undefined>(undefined);
  const selectedIndex = options.findIndex((option) => option.value === value);
  const selectedLabel = options[selectedIndex]?.label ?? "Select an option";
  const listboxId = `${testId}-listbox`;

  useEffect(() => {
    if (!open) return;

    const closeOnOutsideClick = (event: PointerEvent) => {
      if (!containerRef.current?.contains(event.target as Node)) setOpen(false);
    };

    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => document.removeEventListener("pointerdown", closeOnOutsideClick);
  }, [open]);

  useEffect(
    () => () => {
      if (typeaheadTimer.current !== undefined) {
        window.clearTimeout(typeaheadTimer.current);
      }
    },
    [],
  );

  const openMenu = (index = selectedIndex) => {
    setActiveIndex(index < 0 ? 0 : index);
    setOpen(true);
  };

  const moveActiveOption = (index: number) => {
    if (!options.length) return;
    setActiveIndex((index + options.length) % options.length);
  };

  const chooseOption = (index: number) => {
    const option = options[index];
    if (!option) return;
    onChange(option.value);
    setOpen(false);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === "Tab") {
      setOpen(false);
      return;
    }

    if (event.key === "Escape") {
      setOpen(false);
      return;
    }

    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) {
        openMenu(selectedIndex);
      } else {
        moveActiveOption(activeIndex + (event.key === "ArrowDown" ? 1 : -1));
      }
      return;
    }

    if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      setActiveIndex(event.key === "Home" ? 0 : options.length - 1);
      setOpen(true);
      return;
    }

    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (open) chooseOption(activeIndex);
      else openMenu();
      return;
    }

    if (event.key.length !== 1 || event.altKey || event.ctrlKey || event.metaKey) {
      return;
    }

    const query = `${typeahead.current}${event.key}`.toLocaleLowerCase();
    typeahead.current = query;
    if (typeaheadTimer.current !== undefined) {
      window.clearTimeout(typeaheadTimer.current);
    }
    typeaheadTimer.current = window.setTimeout(() => {
      typeahead.current = "";
    }, 500);

    const startIndex = open ? activeIndex + 1 : selectedIndex + 1;
    const matchingIndex = [...options, ...options].findIndex(
      (option, index) =>
        index >= startIndex &&
        option.label.toLocaleLowerCase().startsWith(query),
    );
    if (matchingIndex >= 0) {
      const index = matchingIndex % options.length;
      setActiveIndex(index);
      setOpen(true);
    }
  };

  return (
    <div className="relative min-w-0" ref={containerRef}>
      <div className="flex min-h-11 w-full items-center justify-between gap-3 rounded-xl border border-line bg-white px-3 text-xs font-medium text-slate-700 transition hover:border-stone-500 focus-within:border-stone-500 focus-within:ring-2 focus-within:ring-stone-400/20">
        <span className="whitespace-nowrap">{label}</span>
        <button
          aria-activedescendant={
            open && activeIndex >= 0
              ? `${testId}-option-${activeIndex}`
              : undefined
          }
          aria-autocomplete="none"
          aria-controls={open ? listboxId : undefined}
          aria-expanded={open}
          aria-haspopup="listbox"
          aria-label={label}
          className="flex min-h-10 min-w-0 flex-1 items-center justify-end gap-2 text-right text-xs font-semibold text-ink outline-none focus-visible:outline-none disabled:text-slate-400"
          data-testid={testId}
          disabled={disabled}
          onClick={() => (open ? setOpen(false) : openMenu())}
          onKeyDown={handleKeyDown}
          role="combobox"
          type="button"
        >
          <span className="truncate">{selectedLabel}</span>
          <ChevronDown
            aria-hidden="true"
            className={`shrink-0 text-slate-500 transition-transform ${open ? "rotate-180" : ""}`}
            size={14}
          />
        </button>
      </div>
      {open && (
        <div
          aria-label={`${label} options`}
          className="absolute right-0 top-full z-[60] mt-1 max-h-60 min-w-full overflow-y-auto rounded-lg border border-line bg-white p-1 text-left shadow-lg"
          id={listboxId}
          role="listbox"
        >
          {options.map((option, index) => (
            <div
              aria-selected={option.value === value}
              className={`cursor-pointer rounded-md px-3 py-2 text-xs text-ink ${
                activeIndex === index
                  ? "bg-stone-100"
                  : "hover:bg-stone-100"
              }`}
              id={`${testId}-option-${index}`}
              key={option.value}
              onClick={() => chooseOption(index)}
              onMouseEnter={() => setActiveIndex(index)}
              role="option"
            >
              {option.label}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
