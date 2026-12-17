# Architecture

Commands coordinate providers, playback and storage. Providers expose stable IDs and capabilities. Resolve temporary URLs only when needed. Keep terminal input separate from playback state.
