export class Directory {
    lookup(key: string) {
        return key.trim();
    }
}
export const lookup = (key: string) => new Directory().lookup(key);
